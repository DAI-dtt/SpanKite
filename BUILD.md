# Building SpanKite 1.0.0

Use a clean checkout. Build outputs and virtual environments belong outside the source tree. Do not build from a directory containing project data.

- Windows requires CPython 3.10 x64 with its standard library and .NET Framework 4.8. Run `python build/windows.py ../output`. The script stages packages in the output directory, compiles the launcher and installer, and appends a ZIP archive of runtime and application files. Use an empty directory on the first run. Pinned package versions for this release are listed in build/windows-lock.txt.
- To extract without creating a desktop shortcut, run the installer with `--extract` followed by a new, short absolute directory. To create the portable edition, archive the contents of this extracted directory at ZIP root. Do not archive the installer itself.
- Run `python build/mac.py ../output` to create the Apple Silicon launcher bundle. It is a shell-based .app with a private virtual environment created at first launch. It does not embed CPython or a code-signing identity. macOS requires a native arm64 Python 3.11 installation.
- In an activated source environment, run `python smoke_test.py` for a synthetic workflow test. To regenerate the icon and sample OBJ run `python examples.py`. Use a graphical Windows environment with Chinese fonts for regenerating documentation screenshots.
- Back up the project directory, original images, mesh files and model files before removing or moving the installation. The launcher leaves projects outside the application directory.
