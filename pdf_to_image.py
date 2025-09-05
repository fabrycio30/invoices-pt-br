from pathlib import Path
from pdf2image import convert_from_path
import time

class PDFImageConverter:
    def __init__(self, output_dir="./images", dpi=300):
        """
        Inicializa o conversor de PDF para PNG.
        :param output_dir: Diretório onde as imagens serão salvas.
        :param dpi: Resolução das imagens geradas.
        """
        self.output_dir = Path(output_dir)
        self.dpi = dpi
        self.output_dir.mkdir(parents=True, exist_ok=True)  # cria pasta se não existir

    def pdf_to_png(self, pdf_path):
        """
        Converte um PDF em imagens PNG e salva no diretório configurado.
        Nome do arquivo gerado: nomedoarquivo_img_pg{n}.png
        Retorna a lista de caminhos das imagens geradas.
        """
        pdf_path = Path(pdf_path)

        # Converte PDF em lista de páginas (imagens PIL)
        pages = convert_from_path(str(pdf_path), dpi=self.dpi)

        image_paths = []
        for i, page in enumerate(pages):
            img_name = f"{pdf_path.stem}_img_pg{i}.png"
            img_path = self.output_dir / img_name
            page.save(img_path, "PNG")
            image_paths.append(str(img_path))

        print(f"[OK] {len(image_paths)} imagens salvas em {self.output_dir}")
        return image_paths

    def process_invoices_folder(self, invoices_dir="./invoices"):
        """
        Percorre todos os PDFs na pasta /invoices, gera imagens,
        e renomeia os PDFs após o processamento.
        """
        invoices_dir = Path(invoices_dir)
        invoices_dir.mkdir(parents=True, exist_ok=True)

        for pdf_file in invoices_dir.glob("*.pdf"):
            filename = pdf_file.name

            # Se já foi processado, pula
            if filename.startswith("processed_to_img_"):
                print(f"[SKIP] Já processado: {filename}")
                continue

            print(f"[PROCESSANDO] {filename} ...")
            try:
                # Gera imagens
                self.pdf_to_png(pdf_file)

                # Renomeia PDF
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                new_name = f"processed_to_img_{pdf_file.stem}_em_{timestamp}.pdf"
                pdf_file.rename(invoices_dir / new_name)
                print(f"[RENOMEADO] {filename} → {new_name}")

            except Exception as e:
                print(f"[ERRO] Falha ao processar {filename}: {e}")
