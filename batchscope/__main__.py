import argparse

from batchscope import __version__


def main():
    parser = argparse.ArgumentParser(prog="batchscope")
    parser.add_argument("--version", action="version", version=__version__)
    parser.parse_args()


if __name__ == "__main__":
    main()
