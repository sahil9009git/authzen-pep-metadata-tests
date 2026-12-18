"""Command line: python -m harness.run [--pep NAME | --all] [--vectors FILE ...]"""

import argparse
import sys

from .controls import CONTROLS
from .runner import FAIL, factory_for, reference_factory, run_all
from .spec import SPEC_REF
from .vectors import load


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=f"PEP metadata vectors for {SPEC_REF}")
    parser.add_argument("--pep", default="ReferencePEP",
                        help="ReferencePEP (default) or a control: " + ", ".join(CONTROLS))
    parser.add_argument("--all", action="store_true", help="run the reference PEP and every control")
    parser.add_argument("--vectors", nargs="*", help="vector files (default: vectors/*.json)")
    parser.add_argument("--timeout", type=float, default=0.3, help="PEP timeout in seconds")
    args = parser.parse_args(argv)

    vectors = load(args.vectors)
    names = ["ReferencePEP", *CONTROLS] if args.all else [args.pep]
    reference_failed = False
    for name in names:
        if name == "ReferencePEP":
            factory = reference_factory
        elif name in CONTROLS:
            factory = factory_for(CONTROLS[name])
        else:
            parser.error(f"unknown PEP {name!r}")
        print(f"== {name}")
        results = run_all(vectors, factory, args.timeout)
        for r in results:
            print(r.line())
        counts = {s: sum(r.status == s for r in results) for s in ("PASS", "INFO", "FAIL")}
        print(f"   {counts['PASS']} pass, {counts['INFO']} info, {counts['FAIL']} fail\n")
        if name == "ReferencePEP" and any(r.status == FAIL for r in results):
            reference_failed = True
    return 1 if reference_failed else 0


if __name__ == "__main__":
    sys.exit(main())
