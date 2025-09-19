import os
import pandas as pd
import pdfplumber

EXCEL_PATH = os.path.join('db', 'cedulas.xlsx')
PDF_DIR = os.path.abspath('pdfs')


pdf_files = [f for f in os.listdir(PDF_DIR) if f.lower().endswith('.pdf')]




try:
    df = pd.read_excel(EXCEL_PATH, dtype={'identificacion': str})
except Exception as e:
    print(f"Error leyendo el Excel: {e}")
    exit(1)

# Asegurar columna necesaria
if 'trabaja_actualmente' not in df.columns:
    df['trabaja_actualmente'] = None

def analizar_pdf(pdf_path):
    try:
        with pdfplumber.open(pdf_path) as pdf:
            text = "\n".join(page.extract_text() for page in pdf.pages if page.extract_text())
        # Buscar solo la palabra NO o SI en el contexto de la frase
        if "NO" in text:
            return 0
        elif "SI" in text:
            return 1
        else:
            return None
    except Exception as e:
        print(f"Error leyendo {pdf_path}: {e}")
        return None


# Iterar sobre todos los PDFs de la carpeta y actualizar el Excel en base al ID
total = len(pdf_files)
procesadas = 0
debug_done = False
pdfs_con_cedula = set(os.path.splitext(f)[0] for f in pdf_files)
debug_done = False
for idx, row in df.iterrows():
    cedula = str(row['identificacion']).strip()
    if cedula in pdfs_con_cedula:
        pdf_path = os.path.join(PDF_DIR, f"{cedula}.pdf")
        resultado = analizar_pdf(pdf_path)
        # Depuración: imprimir el resultado y texto extraído para el primer PDF con resultado 1 o None
        if not debug_done and (resultado == 1 or resultado is None):
            import pdfplumber
            with pdfplumber.open(pdf_path) as pdf:
                text = "\n".join(page.extract_text() for page in pdf.pages if page.extract_text())
            print(f"\n[DEBUG] PDF: {cedula}.pdf\nResultado analizar_pdf: {resultado}\nTexto extraído:\n{text}\n")
            debug_done = True
        df.at[idx, 'trabaja_actualmente'] = resultado
    else:
        df.at[idx, 'trabaja_actualmente'] = None
    procesadas = idx + 1
    if procesadas % 10 == 0 or procesadas == len(df):
        print(f"Procesadas: {procesadas}/{len(df)}")

# Guardar el Excel actualizado
try:
    df.to_excel(EXCEL_PATH, index=False)
    print("Excel actualizado correctamente.")
except Exception as e:
    print(f"Error guardando el Excel: {e}")
