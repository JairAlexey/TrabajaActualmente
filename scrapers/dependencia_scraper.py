
import time
import os
import pandas as pd
import tempfile
import requests
import pdfplumber
import warnings
warnings.filterwarnings("ignore")  # Oculta warnings de Python
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
# Usar driver_config para crear el driver con perfil aislado
from scrapers.linkedin_modules import driver_config
# Usar Selenium Wire para capturar requests
from seleniumwire import webdriver as wire_webdriver



def extract_info_from_pdf(pdf_path):
    with pdfplumber.open(pdf_path) as pdf:
        text = "\n".join(page.extract_text() for page in pdf.pages if page.extract_text())
    # Extracción de datos
    trabaja_actualmente = None
    # Buscar "Registro" y determinar si es SI o NO
    if "NO existe registro" in text:
        trabaja_actualmente = 0
    elif "SI existe registro" in text or "existe registro" in text:
        trabaja_actualmente = 1
    return trabaja_actualmente

def main():
    excel_path = os.path.join('db', 'cedulas.xlsx')
    df = pd.read_excel(excel_path, dtype={'identificacion': str})
    # Usar carpeta persistente 'profile' para el user-data-dir y un perfil fijo
    # Usar carpeta fija 'pdfs' para guardar los PDFs
    download_dir = os.path.abspath('pdfs')
    os.makedirs(download_dir, exist_ok=True)
    user_data_dir = os.path.abspath('profile')
    profile_directory = "Profile_1"
    # Limpiar posibles locks previos
    driver_config.limpiar_singleton_lock(user_data_dir, profile_directory)
    options = driver_config.crear_opciones_chrome(user_data_dir, profile_directory)
    # Añadir preferencia de descargas para PDF
    options.add_experimental_option('prefs', {
        'download.default_directory': download_dir,
        'download.prompt_for_download': False,
        'plugins.always_open_pdf_externally': True
    })
    # Silenciar logs de Chrome
    options.add_argument('--log-level=3')
    options.add_argument('--disable-logging')
    options.add_experimental_option('excludeSwitches', ['enable-logging'])
    # Filtrar solo las filas donde 'trabaja_actualmente' está vacío o es null
    df_filtro = df[df['trabaja_actualmente'].isnull()].copy()
    total = len(df_filtro)
    for idx, row in df_filtro.iterrows():
        # Obtener el índice real en el dataframe original
        real_idx = row.name
        # Crear driver y wait para cada cédula
        driver = wire_webdriver.Chrome(options=options)
        wait = WebDriverWait(driver, 20)
        cedula = str(row['identificacion'])
        fecha_nacimiento = row['fecha_nacimiento']
        print(f"Procesando {idx+1}/{total} - Cédula: {cedula}")
        try:
            driver.get('https://calculadoras.trabajo.gob.ec/dependencia')
            time.sleep(2)
            driver.refresh()
            time.sleep(2)
            # Ingresar cédula
            input_cedula = wait.until(EC.presence_of_element_located((By.XPATH, "//input[@placeholder='Identificación']")))
            input_cedula.clear()
            input_cedula.send_keys(cedula)
            time.sleep(2)
            # Ingresar fecha de nacimiento
            input_fecha = wait.until(EC.presence_of_element_located((By.XPATH, "//input[@placeholder='dd/mm/yyyy']")))
            input_fecha.clear()
            # Normalizar la fecha: convertir de MM/DD/YYYY a DD/MM/YYYY
            fecha_str = ""
            if pd.notnull(fecha_nacimiento):
                if isinstance(fecha_nacimiento, str):
                    partes = fecha_nacimiento.split()[0].replace("-", "/").split("/")
                    if len(partes) == 3:
                        mes, dia, anio = partes
                        fecha_str = f"{dia.zfill(2)}/{mes.zfill(2)}/{anio}"
                else:
                    # Si es datetime
                    fecha_str = fecha_nacimiento.strftime("%d/%m/%Y")
            input_fecha.send_keys(fecha_str)
            print(f"[DEBUG] Fecha enviada al input: {fecha_str}")
            time.sleep(2)
            # Click en un div antes de manipular el calendario y presionar Generar
            try:
                div_card_body = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "div.card-body.my-3")))
                div_card_body.click()
                # Segundo click para asegurar el foco fuera del input
                time.sleep(0.5)
                div_card_body.click()
            except Exception:
                pass

            # --- Manipulación del calendario para evitar errores de la web ---
            try:
                # 1. Presionar el botón de calendario
                btn_calendario = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[aria-label="Open calendar"]')))
                btn_calendario.click()
                time.sleep(1)
                # Obtener el mes, año y día deseados
                if pd.notnull(fecha_nacimiento):
                    if isinstance(fecha_nacimiento, str):
                        partes = fecha_nacimiento.split()[0].replace("-", "/").split("/")
                        if len(partes) == 3:
                            mes, dia, anio = partes
                    else:
                        mes = str(fecha_nacimiento.month)
                        dia = str(fecha_nacimiento.day)
                        anio = str(fecha_nacimiento.year)
                else:
                    mes = dia = anio = None
                mes_int = int(mes)
                dia_int = int(dia)
                anio_int = int(anio)
                meses_es = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
                # 2. Cambiar a la vista de años
                btn_periodo = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, 'button.mat-calendar-period-button')))
                btn_periodo.click()
                time.sleep(0.5)
                # 3. Navegar hasta que el rango de años incluya el año deseado
                for _ in range(30):
                    periodo_anos = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'span[id^="mat-calendar-period-label-"]'))).text.strip()
                    # Ejemplo: '1968 to 1991' o '1968 – 1991'
                    import re
                    match = re.search(r'(\d{4})\D+(\d{4})', periodo_anos)
                    if match:
                        anio_inicio = int(match.group(1))
                        anio_fin = int(match.group(2))
                        if anio_inicio <= anio_int <= anio_fin:
                            break
                        elif anio_int < anio_inicio:
                            btn_prev = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, 'button.mat-calendar-previous-button')))
                            btn_prev.click()
                        else:
                            btn_next = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, 'button.mat-calendar-next-button')))
                            btn_next.click()
                        time.sleep(0.2)
                else:
                    print(f"[ERROR] No se pudo navegar al rango de años que incluya: {anio_int}")
                # 4. Seleccionar el año
                btn_anio = wait.until(EC.element_to_be_clickable((By.XPATH, f"//button[@type='button' and contains(@aria-label, '{anio_int}')]")))
                btn_anio.click()
                time.sleep(0.5)
                # 5. Seleccionar el mes (si el calendario lo requiere)
                # Buscar el botón del mes por texto (en español)
                mes_str = meses_es[mes_int-1]
                try:
                    btn_mes = wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[contains(@class,'mat-calendar-content')]//td//span[contains(text(), '{mes_str}')]")))
                    btn_mes.click()
                    time.sleep(0.5)
                except Exception:
                    pass  # Si no hay selección de mes, continuar
                # 6. Seleccionar el día correcto
                btn_dia = wait.until(EC.element_to_be_clickable((By.XPATH, f"//button[contains(@aria-label, 'de') and span[normalize-space(text())='{dia_int}']]")))
                btn_dia.click()
                time.sleep(1)
            except Exception as e:
                print(f"No se pudo manipular el calendario: {e}")
            # Imprimir la fecha que quedó en el input después de manipular el calendario
            try:
                fecha_resultante = input_fecha.get_attribute("value")
                print(f"[DEBUG] Fecha en input después del calendario: {fecha_resultante}")
            except Exception:
                pass

            # Click en Generar
            btn_generar = wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'Generar')]")))
            btn_generar.click()
            time.sleep(2)
            # Esperar a que se abra la nueva pestaña y el PDF cargue completamente
            time.sleep(5)
            # Cambiar a la nueva pestaña
            driver.switch_to.window(driver.window_handles[-1])
            time.sleep(2)
            # Si la URL es blob, intentar extraer el PDF con JS
            pdf_path = None
            if driver.current_url.startswith('blob:'):
                try:
                    # Extraer el blob como base64 usando JS
                    pdf_base64 = driver.execute_async_script('''
                        const callback = arguments[arguments.length - 1];
                        fetch(window.location.href)
                            .then(response => response.blob())
                            .then(blob => {
                                const reader = new FileReader();
                                reader.onloadend = function() {
                                    // Quitar el encabezado "data:application/pdf;base64,"
                                    const base64 = reader.result.split(',')[1];
                                    callback(base64);
                                };
                                reader.readAsDataURL(blob);
                            })
                            .catch(() => callback(null));
                    ''')
                    if pdf_base64:
                        pdf_path = os.path.join(download_dir, f"{cedula}.pdf")
                        import base64
                        with open(pdf_path, 'wb') as f:
                            f.write(base64.b64decode(pdf_base64))
                        print(f"PDF extraído directamente del blob y guardado en: {pdf_path}")
                    else:
                        print("No se pudo extraer el PDF del blob.")
                except Exception as e:
                    print(f"Error extrayendo PDF del blob: {e}")
            # Si no es blob o falló, seguir con el flujo anterior
            if not pdf_path:
                # Limpiar requests previas
                driver.requests.clear()
                # Intentar hacer clic en el botón de descarga usando varios selectores y técnicas
                btn_descargar = None
                selectores = [
                    'div#icon',
                    'cr-icon',
                    'div[aria-label="Descargar"]',
                    'button[aria-label="Download"]',
                    'button[title="Descargar"]',
                    'button[title="Download"]',
                    'div[role="button"]',
                    'div[aria-label*="Descargar"]',
                    'div[aria-label*="Download"]',
                ]
                for selector in selectores:
                    try:
                        btn_descargar = WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
                        # Hacer scroll al botón
                        driver.execute_script("arguments[0].scrollIntoView(true);", btn_descargar)
                        time.sleep(1)
                        btn_descargar.click()
                        print(f"Botón de descarga presionado con selector: {selector}")
                        break
                    except Exception as e:
                        continue
                if not btn_descargar:
                    print("No se pudo hacer clic en el botón de descarga con ningún selector. Guardando HTML para depuración...")
                    with open('ultimo_html_descarga.html', 'w', encoding='utf-8') as f:
                        f.write(driver.page_source)
                    print("HTML de la pestaña guardado en 'ultimo_html_descarga.html'.")
                # Esperar unos segundos para que se realicen las requests
                time.sleep(5)
                # Buscar la request del PDF
                pdf_url = None
                for request in driver.requests:
                    if request.response and request.url.lower().endswith('.pdf'):
                        pdf_url = request.url
                        break
                if pdf_url:
                    print(f"PDF encontrado en la red: {pdf_url}")
                    # Descargar el PDF directamente
                    try:
                        response = requests.get(pdf_url)
                        pdf_path = os.path.join(download_dir, f"{cedula}.pdf")
                        with open(pdf_path, 'wb') as f:
                            f.write(response.content)
                    except Exception as e:
                        print(f"Error descargando PDF desde la red: {e}")
                        continue
                else:
                    print("No se encontró PDF en las requests de red. Intentando buscar en descargas locales...")
                    # Fallback: buscar en la carpeta de descargas
                    pdf_path = None
                    timeout = 60  # segundos
                    elapsed = 0
                    while elapsed < timeout:
                        archivos_pdf = [f for f in os.listdir(download_dir) if f.lower().endswith('.pdf')]
                        if archivos_pdf:
                            archivos_pdf.sort(key=lambda x: os.path.getmtime(os.path.join(download_dir, x)), reverse=True)
                            pdf_path = os.path.join(download_dir, archivos_pdf[0])
                            break
                        time.sleep(1)
                        elapsed += 1
                    if not pdf_path:
                        print(f"No se encontró PDF descargado para {cedula} tras {timeout} segundos.")
                        continue
                time.sleep(2)
            # Extraer información del PDF y guardar en el Excel
            if pdf_path and os.path.exists(pdf_path):
                trabaja_actualmente = extract_info_from_pdf(pdf_path)
                df.at[real_idx, 'trabaja_actualmente'] = trabaja_actualmente
                print(f"Resultado para {cedula}: {trabaja_actualmente}")
            else:
                print(f"No se pudo analizar el PDF para {cedula}.")
            time.sleep(2)
        except Exception as e:
            print(f"Error procesando cédula {cedula}: {e}")
        finally:
            # Cerrar el navegador y limpiar sesión
            try:
                driver.quit()
            except Exception:
                pass
    # Guardar el Excel actualizado
    df.to_excel(excel_path, index=False)

if __name__ == "__main__":
    main()
