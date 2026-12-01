"""Compatibility CLI; maintenance implementation lives in backend/tools."""
if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent/'backend'))
    from tools.check_dupes import main
    main()
