import os
import sys
import email
import tempfile
import shutil
import base64
import re
import subprocess
from pathlib import Path
from email import policy
from email.message import EmailMessage

from bs4 import BeautifulSoup
from weasyprint import HTML
from pypdf import PdfWriter, PdfReader
from PIL import Image

def clean_filename(filename):
    return re.sub(r'[\\/*?:"<>|]', "", filename)

def convert_image_to_pdf(image_path, output_pdf_path):
    try:
        image = Image.open(image_path)
        if image.mode == 'RGBA':
            image = image.convert('RGB')
        image.save(output_pdf_path, "PDF", resolution=100.0)
        return True
    except Exception as e:
        print(f"Error converting image {image_path}: {e}")
        return False

def convert_office_to_pdf(office_path, output_dir):
    try:
        # LibreOffice headless conversion
        cmd = [
            'soffice',
            '--headless',
            '--convert-to',
            'pdf',
            '--outdir',
            output_dir,
            office_path
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
        # Predicted output filename
        filename = Path(office_path).stem + ".pdf"
        output_path = os.path.join(output_dir, filename)
        if os.path.exists(output_path):
            return output_path
        return None
    except Exception as e:
        print(f"Error converting office doc {office_path}: {e}")
        return None

def process_eml(eml_path, output_folder):
    print(f"Processing {eml_path}...")
    with open(eml_path, 'rb') as f:
        msg = email.message_from_binary_file(f, policy=policy.default)

    subject = clean_filename(msg['subject'] or 'No Subject')[:100] # Limit length
    # Use original filename as base if subject is empty or weird, but usually subject is good.
    # actually, user wants "convert the .eml emails to pdf". 
    # Maybe use the eml filename? "250114 von shokri AW_ POR75 Dachsanierung .eml" -> ".pdf"
    
    original_eml_name = Path(eml_path).stem
    final_pdf_name = f"{original_eml_name}.pdf"
    final_pdf_path = os.path.join(output_folder, final_pdf_name)

    # Temporary directory for processing this email
    with tempfile.TemporaryDirectory() as temp_dir:
        html_content = ""
        plain_content = ""
        attachments = []
        cids = {}

        # 1. Extract Body and Attachments
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition"))
                
                if "attachment" in content_disposition:
                    filename = part.get_filename()
                    if filename:
                        filename = clean_filename(filename)
                        filepath = os.path.join(temp_dir, filename)
                        with open(filepath, 'wb') as fp:
                            fp.write(part.get_payload(decode=True))
                        attachments.append(filepath)
                elif "inline" in content_disposition and part.get("Content-ID"):
                     # Inline image/resource
                    cid = part.get("Content-ID").strip('<>')
                    filename = part.get_filename() or f"cid_{cid}"
                    filename = clean_filename(filename)

                    filepath = os.path.join(temp_dir, filename)
                    with open(filepath, 'wb') as fp:
                        fp.write(part.get_payload(decode=True))
                    cids[cid] = filepath
                
                # If it's the body
                elif content_type == "text/html" and "attachment" not in content_disposition:
                     try:
                         html_content = part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8', errors='replace')
                     except:
                         pass
                elif content_type == "text/plain" and "attachment" not in content_disposition:
                     try:
                         plain_content = part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8', errors='replace')
                     except:
                         pass
        else:
            # Not multipart
            try:
                content = msg.get_payload(decode=True).decode(msg.get_content_charset() or 'utf-8', errors='replace')
                if msg.get_content_type() == "text/html":
                    html_content = content
                else:
                    plain_content = content
            except:
                pass

        # 2. Prepare HTML
        if not html_content and plain_content:
            # Convert plain text to simple HTML
            html_content = f"<html><body><pre>{plain_content}</pre></body></html>"
        
        if not html_content:
            print(f"Warning: No readable text body in {eml_path}")
            html_content = "<html><body><p><i>[No readable text body found]</i></p></body></html>"

        # 3. Handle CIDs in HTML
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Replace cid: images with local path (WeasyPrint supports local paths)
        # Or better, base64 to avoid path issues? local path is fine with WeasyPrint if base_url is set.
        for img in soup.find_all('img'):
            src = img.get('src')
            if src and src.startswith('cid:'):
                cid = src.replace('cid:', '')
                if cid in cids:
                    # WeasyPrint needs file:// URI or just absolute path
                    img['src'] = Path(cids[cid]).as_uri()
        
        # Also headers info
        headers_html = f"""
        <div style="border-bottom: 1px solid #ccc; margin-bottom: 20px; padding-bottom: 10px; font-family: sans-serif;">
            <p><strong>Von:</strong> {msg['From']}</p>
            <p><strong>Gesendet:</strong> {msg['Date']}</p>
            <p><strong>An:</strong> {msg['To']}</p>
            <p><strong>Betreff:</strong> {msg['Subject']}</p>
        </div>
        """
        if soup.body:
            soup.body.insert(0, BeautifulSoup(headers_html, 'html.parser'))
        else:
            soup.append(BeautifulSoup(f"<body>{headers_html}</body>", 'html.parser'))

        processed_html_path = os.path.join(temp_dir, "email.html")
        with open(processed_html_path, "w", encoding="utf-8") as f:
            f.write(str(soup))

        # 4. Convert Email Body to PDF
        body_pdf_path = os.path.join(temp_dir, "body.pdf")
        try:
            HTML(processed_html_path, base_url=temp_dir).write_pdf(body_pdf_path)
        except Exception as e:
            print(f"Failed to convert email body to PDF: {e}")
            return

        # 5. Process Attachments and Merge
        merger = PdfWriter()
        
        # Add Body
        merger.append(body_pdf_path)

        for attachment in attachments:
            ext = os.path.splitext(attachment)[1].lower()
            pdf_path = None
            
            if ext == '.pdf':
                try:
                    merger.append(attachment)
                    print(f"Appended PDF attachment: {os.path.basename(attachment)}")
                except Exception as e:
                    print(f"Failed to append PDF {attachment}: {e}")

            elif ext in ['.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff']:
                img_pdf_path = attachment + ".pdf"
                if convert_image_to_pdf(attachment, img_pdf_path):
                     merger.append(img_pdf_path)
                     print(f"Converted and appended image: {os.path.basename(attachment)}")

            elif ext in ['.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.odt', '.ods', '.odp']:
                office_pdf = convert_office_to_pdf(attachment, temp_dir)
                if office_pdf:
                    merger.append(office_pdf)
                    print(f"Converted and appended office doc: {os.path.basename(attachment)}")
            
            else:
                print(f"Skipping unsupported attachment type: {os.path.basename(attachment)}")

        # 6. Write Final PDF
        with open(final_pdf_path, "wb") as f_out:
            merger.write(f_out)
        
        print(f"Successfully created: {final_pdf_path}")

def main():
    if len(sys.argv) < 2:
        print("Usage: python convert_eml_to_pdf.py <folder_path>")
        sys.exit(1)

    input_folder = sys.argv[1]
    
    if not os.path.isdir(input_folder):
        print(f"Error: {input_folder} is not a directory.")
        sys.exit(1)

    for root, dirs, files in os.walk(input_folder):
        for file in files:
            if file.lower().endswith('.eml'):
                eml_path = os.path.join(root, file)
                # Save in the same folder
                process_eml(eml_path, root)

if __name__ == "__main__":
    main()
