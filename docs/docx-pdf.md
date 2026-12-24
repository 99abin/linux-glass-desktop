# Convert DOCX to PDF in Files

Right-click a single local `.docx` file anywhere in Files and choose **Convert → PDF**. Uppercase `.DOCX` extensions work too. A progress notification is replaced by a success or error notification when conversion finishes.

The PDF is saved beside the original DOCX. Existing PDFs are never overwritten: if `Report.pdf` exists, the new output is `Report (2).pdf`, then `Report (3).pdf`, and so on. The original DOCX is only read; LibreOffice converts a temporary copy with an isolated user profile. Its contents, modification timestamp and permissions stay unchanged. The PDF inherits the original's read/write permissions. Temporary files are cleaned up on completion or failure.

Conversion uses locally installed LibreOffice Writer. Installed fonts and LibreOffice's Word layout support determine the PDF rendering. Password-protected and malformed files produce an error; no password is requested or stored. The menu is not shown for directories, other file types, multiple selections or remote URIs.

## Install separately

On the tested Ubuntu 22.04 / Files 42 setup:

```bash
sudo apt install python3-nautilus python3-gi libreoffice-writer
python3 docx-pdf/install.py
nautilus -q
```

Reopen Files to load the extension. Finish active file transfers before restarting Files. This is an optional installer, separate from the main desktop profile.

Installed files:

- `~/.local/share/glass-docx-pdf/`: conversion helper and notification launcher.
- `~/.local/share/nautilus-python/extensions/glass-docx-pdf.py`: Convert submenu provider.

To uninstall, remove those two paths and restart Files. Existing DOCX and PDF documents are kept.

## Verification

```bash
python3 -m unittest discover -s docx-pdf/tests -v
```

Tests convert a generated DOCX with LibreOffice, check PDF text with `pdftotext`, verify the original's content and modification timestamp, check original PDF preservation and collision numbering, reject malformed inputs, and exercise the real Nautilus submenu API. Tests do not use private documents.
