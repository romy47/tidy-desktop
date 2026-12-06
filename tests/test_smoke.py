from tidy_desktop import __version__, main


def test_version_is_set() -> None:
    assert __version__


def test_main_prints_version(capsys) -> None:
    main()
    assert __version__ in capsys.readouterr().out
