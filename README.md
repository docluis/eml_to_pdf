# EML to PDF Converter (macOS Guide)

This script searches a specified folder (and subfolders) for `.eml` files and converts each one into a `.pdf` file.
It includes the email body (HTML or Text) and appends supported attachments (PDF, Images, Office Docs) to the final PDF.

## Prerequisites

You need `Homebrew` to install the required system libraries and tools.

1.  **Install System Dependencies**:
    ```bash
    brew install python libreoffice weasyprint
    ```
    *Note: `libreoffice` is required to convert Office documents (Word, Excel, PowerPoint) to PDF.*

2.  **Verify Installation**:
    Make sure `soffice` is in your PATH (usually handled by brew, or standard macOS install).
    ```bash
    soffice --version
    ```

## Installation

1.  **Open Terminal** and navigate to this folder.

2.  **Create a Virtual Environment** (Recommended):
    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    ```

3.  **Install Python Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

## Usage

Run the script by providing the path to the folder containing your `.eml` files.

```bash
# Activate venv if not already active
source .venv/bin/activate

# Run the converter
python convert_eml_to_pdf.py "/Path/To/Your/Email/Folder"
```

The script will:
-   Recursively find all `.eml` files.
-   Convert each email body to PDF.
-   Convert and append attachments.
-   Save the final PDF in the same folder as the original `.eml` file.

### Supported Attachments
-   **PDF**: Appended directly.
-   **Images** (`.jpg`, `.png`, etc.): Converted and appended.
-   **Office** (`.docx`, `.xlsx`, `.pptx`, etc.): Converted via LibreOffice and appended.
-   **Inline Images**: Embedded in the email body.
