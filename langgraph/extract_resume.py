from pypdf import PdfReader

def extract_text(pdf_path):
    reader = PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text()
    return text

if __name__ == "__main__":
    resume_path = r"C:\Users\user\Downloads\Sanjay_Kumar_B_Resume.pdf"
    content = extract_text(resume_path)
    print(content)
