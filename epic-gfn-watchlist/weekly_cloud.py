#!/usr/bin/env python3
"""Weekly multi-service digest; successful runs acknowledge a specific rotation."""

import os
import sys

import cloud_watchlist
import toolkit_core as core

STAMP = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".last_cloud_run")


def run(args):
    return cloud_watchlist.run(args)


def main(argv=None):
    parser = cloud_watchlist.make_parser()
    parser.description = "Weekly multi-service free-games digest"
    parser.add_argument("--wait", action="store_true",
                        help="wait for the next rotation's full grace period")
    parser.add_argument("--if-due", action="store_true",
                        help="run only for an unhandled settled rotation")
    args = parser.parse_args(argv)
    try:
        rotation = core.prepare_weekly(args, STAMP)
        if rotation is None:
            return 0
        status = run(args)
        if status == 0:
            core.mark_ran(STAMP, rotation=rotation)
        return status
    except (OSError, ValueError) as exc:
        print(f"weekly-cloud: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
