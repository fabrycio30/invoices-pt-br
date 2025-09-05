
### Para resolvero erro de modolo paddle não encontrado 
```python
pip install paddleocr --upgrade
pip install paddlepaddle
```




#1 - Convert PDF to images
from pdf_to_image import PDFImageConverter

from pathlib import Path
from collections import defaultdict
import json

def group_invoice_images(images_dir="./images"):
    """
    Agrupa as imagens de cada nota fiscal pelo prefixo antes de '_img_pgN.png'.
    Retorna um dicionário {nome_nota: [lista_de_imagens]}.
    """
    images_dir = Path(images_dir)
    groups = defaultdict(list)

    for img_file in sorted(images_dir.glob("*.png")):
        # Remove o sufixo _img_pgN.png para obter o nome base da nota
        base_name = "_".join(img_file.stem.split("_img_pg")[0:-1])
        groups[base_name].append(str(img_file))

    return groups




def extract_texts_from_invoices(images_dir="./images", output_dir="./output"):
    """
    Roda OCR em todas as imagens agrupadas por nota fiscal
    e retorna JSON consolidado com rec_texts concatenados por nota.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Inicializa OCR
    ocr = PaddleOCR(
    use_doc_orientation_classify=False, 
    use_doc_unwarping=False, 
    use_textline_orientation=False,
    lang='pt'
    )
    # Agrupa imagens
    groups = group_invoice_images(images_dir)

    invoices_data = {}

    for nota, imagens in groups.items():
        print(f"\n[PROCESSANDO NOTA] {nota} ({len(imagens)} páginas)")
        all_texts = []  # lista temporária para concatenar rec_texts de todas as páginas

        for img_path in imagens:
            print(f"   -> Página: {img_path}")

            result = ocr.predict(img_path)

            # percorre resultados da página
            for res in result:
                res_json = res.to_dict()  # pega json como dict
                rec_texts = res_json.get("rec_texts", [])
                all_texts.extend(rec_texts)  # acumula textos

        # salva resultado consolidado da nota
        invoices_data[nota] = {"rec_texts": all_texts}

        # grava em disco um json por nota
        output_file = output_dir / f"{nota}_consolidado.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(invoices_data[nota], f, ensure_ascii=False, indent=4)

        print(f"[OK] JSON consolidado salvo em {output_file}")

    return invoices_data

if __name__ == "__main__":
    #converter = PDFImageConverter(output_dir="./images", dpi=300)
    #converter.process_invoices_folder("./invoices")

    # 2 - OCR
    from paddleocr import PaddleOCR

    extract_texts_from_invoices(images_dir="./images", output_dir="./output")
    



#result = ocr.predict(r"C:\Users\fabry\Documents\dev\regiane\app_notas\invoices\imgs\2-pt.png")
#for res in result:
#    res.print()
#    res.save_to_img("output")
#    res.save_to_json("output")