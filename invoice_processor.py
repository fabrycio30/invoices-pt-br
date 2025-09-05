#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sistema para Processamento de Notas Fiscais
Autor: Fabríco Almeida
Data: 2025

Dependências necessárias:
pip install paddleocr pdf2image pillow regex python-dateutil
# Para Linux: sudo apt-get install poppler-utils
# Para Windows: baixar poppler-utils
"""

import os
import json
import re
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import fitz  # PyMuPDF - alternativa mais leve que pdf2image
from paddleocr import PaddleOCR
import unicodedata

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('invoice_processor.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class InvoiceProcessor:
    def __init__(self, invoices_dir: str = "invoices", output_dir: str = "output"):
        """
        Inicializa o processador de notas fiscais
        
        Args:
            invoices_dir: Diretório com as notas fiscais
            output_dir: Diretório de saída dos JSONs
        """
        self.invoices_dir = Path(invoices_dir)
        self.output_dir = Path(output_dir)
        
        # Cria diretórios se não existirem
        self.invoices_dir.mkdir(exist_ok=True)
        self.output_dir.mkdir(exist_ok=True)
        
        # Inicializa OCR
        self.ocr = PaddleOCR(use_angle_cls=True, lang='pt')
        
        # Padrões regex para extração
        self.patterns = self._compile_patterns()
        
        logger.info(f"Sistema inicializado - Pasta notas: {self.invoices_dir}, Pasta saída: {self.output_dir}")

    def _compile_patterns(self) -> Dict[str, re.Pattern]:
        """Compila padrões regex para extração de dados"""
        return {
            # CNPJ
            'cnpj': re.compile(r'CNPJ[:\s]*(\d{2}\.?\d{3}\.?\d{3}\/?\d{4}-?\d{2})', re.IGNORECASE),
            
            # CPF
            'cpf': re.compile(r'CPF[:\s]*(\d{3}\.?\d{3}\.?\d{3}-?\d{2})', re.IGNORECASE),
            
            # Valores monetários
            'valor': re.compile(r'R\$\s*(\d{1,3}(?:\.\d{3})*(?:,\d{2})?)', re.IGNORECASE),
            
            # Datas (formato brasileiro)
            'data': re.compile(r'(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{4})', re.IGNORECASE),
            
            # Número de nota/fatura
            'numero_nota': re.compile(r'(?:nota|fatura|n[ºo°])[:\s]*(\d+(?:\/\d+)?)', re.IGNORECASE),
            
            # Email
            'email': re.compile(r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', re.IGNORECASE),
            
            # Telefone
            'telefone': re.compile(r'(?:tel|fone)[:\s]*(\+?\d{2}\s?\d{2}\s?\d{4,5}-?\d{4})', re.IGNORECASE),
            
            # CEP
            'cep': re.compile(r'CEP[:\s]*(\d{5}-?\d{3})', re.IGNORECASE),
            
            # Impostos específicos
            'irrf': re.compile(r'IRRF[:\s]*R?\$?\s*(\d{1,3}(?:\.\d{3})*(?:,\d{2})?)', re.IGNORECASE),
            'pis': re.compile(r'PIS[:\s]*R?\$?\s*(\d{1,3}(?:\.\d{3})*(?:,\d{2})?)', re.IGNORECASE),
            'cofins': re.compile(r'COFINS[:\s]*R?\$?\s*(\d{1,3}(?:\.\d{3})*(?:,\d{2})?)', re.IGNORECASE),
            'csll': re.compile(r'CSLL[:\s]*R?\$?\s*(\d{1,3}(?:\.\d{3})*(?:,\d{2})?)', re.IGNORECASE),
        }

    def _normalize_text(self, text: str) -> str:
        """Normaliza texto removendo acentos e caracteres especiais"""
        if not text:
            return ""
        # Remove acentos
        text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
        # Limpa espaços extras
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def _convert_pdf_to_text(self, pdf_path: Path) -> str:
        """
        Converte PDF em texto usando PyMuPDF + OCR como fallback
        
        Args:
            pdf_path: Caminho para o arquivo PDF
            
        Returns:
            Texto extraído do PDF
        """
        try:
            # Tenta extrair texto diretamente do PDF
            doc = fitz.open(pdf_path)
            text_content = ""
            
            for page_num in range(doc.page_count):
                page = doc.load_page(page_num)
                text = page.get_text()
                
                # Se não há texto extraível, usa OCR
                if not text.strip():
                    # Converte página em imagem
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom
                    img_data = pix.tobytes("png")
                    
                    # Aplica OCR na imagem
                    result = self.ocr.ocr(img_data, cls=True)
                    if result and result[0]:
                        ocr_text = " ".join([line[1][0] for line in result[0] if line[1][1] > 0.8])
                        text = ocr_text
                
                text_content += text + "\n"
            
            doc.close()
            return text_content
            
        except Exception as e:
            logger.error(f"Erro ao processar PDF {pdf_path}: {e}")
            return ""

    def _extract_field(self, text: str, pattern_name: str, default: str = "") -> str:
        """
        Extrai campo específico do texto usando regex
        
        Args:
            text: Texto para busca
            pattern_name: Nome do padrão no dicionário self.patterns
            default: Valor padrão se não encontrar
            
        Returns:
            Valor extraído ou padrão
        """
        if pattern_name not in self.patterns:
            return default
        
        match = self.patterns[pattern_name].search(text)
        return match.group(1) if match else default

    def _extract_all_values(self, text: str, pattern_name: str) -> List[str]:
        """
        Extrai todos os valores que correspondem ao padrão
        
        Args:
            text: Texto para busca
            pattern_name: Nome do padrão
            
        Returns:
            Lista com todos os valores encontrados
        """
        if pattern_name not in self.patterns:
            return []
        
        return self.patterns[pattern_name].findall(text)

    def _clean_monetary_value(self, value: str) -> float:
        """
        Limpa e converte valor monetário para float
        
        Args:
            value: Valor em formato string (ex: "1.234,56")
            
        Returns:
            Valor em float
        """
        if not value:
            return 0.0
        
        # Remove R$, espaços
        clean_value = re.sub(r'[R$\s]', '', value)
        # Converte formato brasileiro para float
        clean_value = clean_value.replace('.', '').replace(',', '.')
        
        try:
            return float(clean_value)
        except ValueError:
            return 0.0

    def _extract_company_info(self, text: str) -> Dict[str, str]:
        """
        Extrai informações da empresa emissora
        
        Args:
            text: Texto completo do documento
            
        Returns:
            Dicionário com informações da empresa
        """
        # Estratégia: busca por padrões comuns de cabeçalho
        lines = text.split('\n')
        company_info = {
            'nome': '',
            'cnpj': self._extract_field(text, 'cnpj'),
            'endereco': '',
            'telefone': self._extract_field(text, 'telefone'),
            'email': self._extract_field(text, 'email'),
            'cep': self._extract_field(text, 'cep')
        }
        
        # Busca nome da empresa (geralmente nas primeiras linhas)
        for i, line in enumerate(lines[:10]):
            line = line.strip()
            if (len(line) > 10 and 
                not re.search(r'\d{2}[\/\-\.]\d{2}[\/\-\.]\d{4}', line) and  # Não é data
                not re.search(r'CNPJ|CPF|R\$', line, re.IGNORECASE) and  # Não contém CNPJ/CPF/valores
                len(line.split()) <= 8):  # Não é muito longa
                if not company_info['nome']:
                    company_info['nome'] = line
                elif 'endereco' not in company_info or not company_info['endereco']:
                    company_info['endereco'] = line
                    break
        
        return company_info

    def _extract_client_info(self, text: str) -> Dict[str, str]:
        """
        Extrai informações do cliente
        
        Args:
            text: Texto completo do documento
            
        Returns:
            Dicionário com informações do cliente
        """
        # Busca por "VIRTU" que aparece nos exemplos como cliente
        client_info = {
            'nome': '',
            'cnpj': '',
            'endereco': '',
        }
        
        # Busca por padrões de cliente
        lines = text.split('\n')
        for i, line in enumerate(lines):
            if 'VIRTU' in line.upper():
                client_info['nome'] = line.strip()
                # Busca CNPJ e endereço nas linhas seguintes
                for j in range(i+1, min(i+5, len(lines))):
                    next_line = lines[j].strip()
                    if 'CNPJ' in next_line.upper():
                        client_info['cnpj'] = self._extract_field(next_line, 'cnpj')
                    elif self._extract_field(next_line, 'cep'):
                        client_info['endereco'] = next_line
                break
        
        return client_info

    def _extract_financial_info(self, text: str) -> Dict[str, Any]:
        """
        Extrai informações financeiras
        
        Args:
            text: Texto completo do documento
            
        Returns:
            Dicionário com informações financeiras
        """
        financial_info = {
            'honorarios': 0.0,
            'irrf': 0.0,
            'pis': 0.0,
            'cofins': 0.0,
            'csll': 0.0,
            'valor_liquido': 0.0,
            'total_pagar': 0.0
        }
        
        # Extrai impostos específicos
        for tax in ['irrf', 'pis', 'cofins', 'csll']:
            value = self._extract_field(text, tax)
            if value:
                financial_info[tax] = self._clean_monetary_value(value)
        
        # Busca por honorários e totais usando contexto
        lines = text.split('\n')
        for line in lines:
            line_upper = line.upper()
            
            if 'HONORÁRIO' in line_upper and 'R$' in line_upper:
                values = self._extract_all_values(line, 'valor')
                if values:
                    financial_info['honorarios'] = self._clean_monetary_value(values[0])
            
            elif any(term in line_upper for term in ['VALOR LÍQUIDO', 'LIQUIDO']):
                values = self._extract_all_values(line, 'valor')
                if values:
                    financial_info['valor_liquido'] = self._clean_monetary_value(values[-1])
            
            elif any(term in line_upper for term in ['TOTAL A PAGAR', 'TOTAL PAGAR']):
                values = self._extract_all_values(line, 'valor')
                if values:
                    financial_info['total_pagar'] = self._clean_monetary_value(values[-1])
        
        return financial_info

    def process_invoice(self, pdf_path: Path) -> Dict[str, Any]:
        """
        Processa uma nota fiscal individual
        
        Args:
            pdf_path: Caminho para o arquivo PDF
            
        Returns:
            Dicionário com dados extraídos
        """
        logger.info(f"Processando: {pdf_path.name}")
        
        # Extrai texto do PDF
        text = self._convert_pdf_to_text(pdf_path)
        
        if not text.strip():
            logger.warning(f"Não foi possível extrair texto de {pdf_path.name}")
            return {}
        
        # Estrutura de dados de saída
        invoice_data = {
            'arquivo_original': pdf_path.name,
            'processado_em': datetime.now().isoformat(),
            'emissor': self._extract_company_info(text),
            'cliente': self._extract_client_info(text),
            'numero_nota': self._extract_field(text, 'numero_nota'),
            'data_emissao': self._extract_field(text, 'data'),
            'financeiro': self._extract_financial_info(text),
            'texto_completo': text[:1000] + "..." if len(text) > 1000 else text  # Primeiros 1000 chars
        }
        
        # Extrai todas as datas encontradas
        all_dates = self._extract_all_values(text, 'data')
        if len(all_dates) >= 2:
            invoice_data['data_vencimento'] = all_dates[1]
        elif len(all_dates) == 1:
            invoice_data['data_vencimento'] = all_dates[0]
        else:
            invoice_data['data_vencimento'] = ""
        
        return invoice_data

    def is_processed(self, filename: str) -> bool:
        """
        Verifica se arquivo já foi processado
        
        Args:
            filename: Nome do arquivo
            
        Returns:
            True se já foi processado
        """
        return filename.startswith('processado_em_')

    def rename_processed_file(self, file_path: Path) -> Path:
        """
        Renomeia arquivo processado com timestamp
        
        Args:
            file_path: Caminho do arquivo original
            
        Returns:
            Novo caminho do arquivo
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        new_name = f"processado_em_{timestamp}_{file_path.name}"
        new_path = file_path.parent / new_name
        file_path.rename(new_path)
        logger.info(f"Arquivo renomeado: {file_path.name} -> {new_name}")
        return new_path

    def save_json_output(self, data: Dict[str, Any], original_filename: str) -> Path:
        """
        Salva dados extraídos em arquivo JSON
        
        Args:
            data: Dados extraídos
            original_filename: Nome do arquivo original
            
        Returns:
            Caminho do arquivo JSON criado
        """
        # Nome do arquivo JSON baseado no original
        json_filename = f"{Path(original_filename).stem}.json"
        json_path = self.output_dir / json_filename
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"JSON salvo: {json_path}")
        return json_path

    def process_all_invoices(self) -> Dict[str, Any]:
        """
        Processa todas as notas fiscais não processadas
        
        Returns:
            Relatório do processamento
        """
        logger.info("Iniciando processamento de todas as notas fiscais")
        
        # Lista arquivos PDF não processados
        pdf_files = [
            f for f in self.invoices_dir.glob("*.pdf") 
            if not self.is_processed(f.name)
        ]
        
        if not pdf_files:
            logger.info("Nenhum arquivo novo para processar")
            return {'processados': 0, 'erros': 0, 'detalhes': []}
        
        logger.info(f"Encontrados {len(pdf_files)} arquivos para processar")
        
        # Relatório de processamento
        report = {
            'processados': 0,
            'erros': 0,
            'detalhes': [],
            'timestamp': datetime.now().isoformat()
        }
        
        for pdf_file in pdf_files:
            try:
                # Processa a nota fiscal
                invoice_data = self.process_invoice(pdf_file)
                
                if invoice_data:
                    # Salva JSON
                    self.save_json_output(invoice_data, pdf_file.name)
                    
                    # Renomeia arquivo processado
                    self.rename_processed_file(pdf_file)
                    
                    report['processados'] += 1
                    report['detalhes'].append({
                        'arquivo': pdf_file.name,
                        'status': 'sucesso',
                        'dados_extraidos': len([k for k, v in invoice_data.items() if v])
                    })
                else:
                    report['erros'] += 1
                    report['detalhes'].append({
                        'arquivo': pdf_file.name,
                        'status': 'erro',
                        'motivo': 'Não foi possível extrair dados'
                    })
                
            except Exception as e:
                logger.error(f"Erro ao processar {pdf_file.name}: {e}")
                report['erros'] += 1
                report['detalhes'].append({
                    'arquivo': pdf_file.name,
                    'status': 'erro',
                    'motivo': str(e)
                })
        
        # Salva relatório
        report_path = self.output_dir / f"relatorio_processamento_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Processamento concluído: {report['processados']} sucessos, {report['erros']} erros")
        return report

def main():
    """Função principal"""
    try:
        # Inicializa processador
        processor = InvoiceProcessor()
        
        # Processa todas as notas fiscais
        report = processor.process_all_invoices()
        
        print(f"\n=== RELATÓRIO DE PROCESSAMENTO ===")
        print(f"Arquivos processados com sucesso: {report['processados']}")
        print(f"Arquivos com erro: {report['erros']}")
        print(f"Detalhes salvos em: output/relatorio_processamento_*.json")
        
        return 0
        
    except Exception as e:
        logger.error(f"Erro fatal: {e}")
        return 1

if __name__ == "__main__":
    exit(main())