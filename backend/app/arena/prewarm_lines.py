"""Retired global prewarm CLI: live replies require an exact, reviewed context."""
import argparse


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario', help='Legacy scenario option; global prewarm is retired.')
    parser.add_argument('--per-pool', type=int, help='Legacy pool target; no longer used.')
    parser.parse_args(argv)
    parser.error(
        'Global prewarm is retired: its replies lack the live context and review keys. '
        'No database or provider was contacted. Use normal contextual generation and '
        'the existing background reply review; see docs/semantic-cache-and-user-sync.md.'
    )


if __name__ == '__main__':
    main()
