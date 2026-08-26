#!/usr/bin/env python

# Checks the concatenated rule set packs that build.py writes to ./docker/output/.
#
# build.py concatenates every rule file in a pack into one .guard file, and the
# Dockerfile COPYs that directory into the published image. Concatenation merges
# what were per-file variable scopes into a single file-level scope, so two rule
# files that each declare `let X` at column 0 produce one pack declaring `let X`
# twice. cfn-guard rejects a file-level variable that is assigned more than once,
# because which assignment wins depends on the kind of each value rather than on
# their order.
#
# Every rule file parses on its own, so `cfn-guard test -d ./rules/` cannot see
# this. It is only visible in the built packs, which is what this script reads.

import argparse
import collections
import glob
import os
import re
import sys

FILE_LEVEL_LET = re.compile(r'^let\s+([A-Za-z_][A-Za-z0-9_]*)', re.M)


def duplicate_file_level_variables(pack_path):
  # Anchored at column 0 on purpose: an indented `let` is scoped to its rule and
  # cannot collide at the file level.
  with open(pack_path) as pack:
    names = FILE_LEVEL_LET.findall(pack.read())
  counts = collections.Counter(names)
  return sorted((name, count) for name, count in counts.items() if count > 1)


def main(output_directory):
  packs = sorted(glob.glob(os.path.join(output_directory, '*.guard')))
  if not packs:
    print("no packs found in " + output_directory +
          " -- run mappings/build.py -r <version> first")
    return 1

  failed = []
  for pack_path in packs:
    duplicates = duplicate_file_level_variables(pack_path)
    if duplicates:
      failed.append(pack_path)
      print("FAIL " + os.path.basename(pack_path))
      for name, count in duplicates:
        print("       file-level variable '" + name + "' is assigned " +
              str(count) + " times")
    else:
      print("ok   " + os.path.basename(pack_path))

  print("\nchecked " + str(len(packs)) + " packs, " + str(len(failed)) + " failed")
  if failed:
    print("\nTwo rule files in the same rule set declare the same column-0 `let`.")
    print("Rename one of them, and every reference to it in the same file, so the")
    print("name is unique across the rule set. Rule names must not change.")
    return 1
  return 0


if __name__ == '__main__':
  parser = argparse.ArgumentParser(
      description='Guard Rules Registry built-pack checks')
  parser.add_argument("-o", "--output", required=False,
                      default="./docker/output",
                      help="Directory of the built rule set packs")
  args = parser.parse_args()
  sys.exit(main(args.output))
