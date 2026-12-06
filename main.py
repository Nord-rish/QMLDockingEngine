if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent / "src"))
    from qml_docking_engine.app import main

    raise SystemExit(main())
