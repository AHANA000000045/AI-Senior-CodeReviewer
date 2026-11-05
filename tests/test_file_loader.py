from backend.utils.file_loader import load_prioritized_files


def test_ignored_folders_are_skipped(tmp_path):
    for folder, name in [(".venv/lib", "x.py"), ("node_modules/pkg", "y.js"), ("src", "app.py"), (".git", "z.py")]:
        (tmp_path / folder).mkdir(parents=True)
        (tmp_path / folder / name).write_text("print(1)\n")

    paths = [f.path for f in load_prioritized_files(str(tmp_path), max_files=50)]
    assert paths == ["src/app.py"]


def test_gitignore_patterns_are_respected(tmp_path):
    (tmp_path / ".gitignore").write_text("secret_dir/\n")
    (tmp_path / "secret_dir").mkdir()
    (tmp_path / "secret_dir" / "keys.py").write_text("KEY = 1\n")
    (tmp_path / "main.py").write_text("print(1)\n")

    paths = [f.path for f in load_prioritized_files(str(tmp_path), max_files=50)]
    assert "secret_dir/keys.py" not in paths
    assert "main.py" in paths


def test_max_files_is_respected(tmp_path):
    for i in range(10):
        (tmp_path / f"m{i}.py").write_text("x = 1\n")
    assert len(load_prioritized_files(str(tmp_path), max_files=5)) == 5
