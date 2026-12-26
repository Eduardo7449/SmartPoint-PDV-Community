import qrcode
from io import BytesIO
import base64

class PixQRCodeGenerator:
    def __init__(self):
        # IDs dos campos do PIX
        self.PAYLOAD_FORMAT_INDICATOR = "00"
        self.POINT_OF_INITIATION_METHOD = "01"
        self.MERCHANT_ACCOUNT_INFORMATION = "26"
        self.MERCHANT_CATEGORY_CODE = "52"
        self.TRANSACTION_CURRENCY = "53"
        self.TRANSACTION_AMOUNT = "54"
        self.COUNTRY_CODE = "58"
        self.MERCHANT_NAME = "59"
        self.MERCHANT_CITY = "60"
        self.ADDITIONAL_DATA_FIELD = "62"
        self.CRC16 = "63"

        # Sub-IDs para merchant account information
        self.GUI = "00"
        self.KEY = "01"
        self.DESCRIPTION = "02"

        # Sub-IDs para additional data field
        self.TXID = "05"

    def _crc16_ccitt(self, data):
        """
        Calcula CRC16-CCITT (polinômio 0x1021, valor inicial 0xFFFF)
        Implementação própria para evitar dependências externas
        """
        if isinstance(data, str):
            data = data.encode('utf-8')

        crc = 0xFFFF
        for byte in data:
            crc ^= byte << 8
            for _ in range(8):
                if crc & 0x8000:
                    crc = (crc << 1) ^ 0x1021
                else:
                    crc <<= 1
                crc &= 0xFFFF
        return crc

    def _format_field(self, field_id, value):
        """Formata um campo no padrão PIX: ID + TAMANHO + VALOR"""
        if not value:
            return ""

        value_str = str(value)
        size = str(len(value_str)).zfill(2)
        return field_id + size + value_str

    def _calculate_crc16(self, payload):
        """Calcula o CRC16 do payload"""
        crc_payload = payload + self.CRC16 + "04"
        crc = self._crc16_ccitt(crc_payload)
        return format(crc, '04X')

    def generate_pix_payload(self, pix_key, merchant_name, merchant_city,
                           amount=None, description=None, txid=None):
        """
        Gera o payload do PIX

        Args:
            pix_key (str): Chave PIX (CPF, CNPJ, email, telefone ou chave aleatória)
            merchant_name (str): Nome do recebedor
            merchant_city (str): Cidade do recebedor
            amount (float, optional): Valor da transação
            description (str, optional): Descrição da transação
            txid (str, optional): ID da transação
        """

        # Payload format indicator
        payload = self._format_field(self.PAYLOAD_FORMAT_INDICATOR, "01")

        # Point of initiation method (12 para QR dinâmico, 11 para estático)
        if amount:
            payload += self._format_field(self.POINT_OF_INITIATION_METHOD, "12")
        else:
            payload += self._format_field(self.POINT_OF_INITIATION_METHOD, "11")

        # Merchant Account Information
        merchant_info = ""
        merchant_info += self._format_field(self.GUI, "br.gov.bcb.pix")
        merchant_info += self._format_field(self.KEY, pix_key)
        if description:
            merchant_info += self._format_field(self.DESCRIPTION, description)

        payload += self._format_field(self.MERCHANT_ACCOUNT_INFORMATION, merchant_info)

        # Merchant Category Code (0000 para pessoa física)
        payload += self._format_field(self.MERCHANT_CATEGORY_CODE, "0000")

        # Transaction Currency (986 = BRL)
        payload += self._format_field(self.TRANSACTION_CURRENCY, "986")

        # Transaction Amount
        if amount:
            payload += self._format_field(self.TRANSACTION_AMOUNT, f"{amount:.2f}")

        # Country Code
        payload += self._format_field(self.COUNTRY_CODE, "BR")

        # Merchant Name
        payload += self._format_field(self.MERCHANT_NAME, merchant_name[:25])

        # Merchant City
        payload += self._format_field(self.MERCHANT_CITY, merchant_city[:15])

        # Additional Data Field Template
        if txid:
            additional_data = self._format_field(self.TXID, txid)
            payload += self._format_field(self.ADDITIONAL_DATA_FIELD, additional_data)

        # CRC16
        crc = self._calculate_crc16(payload)
        payload += self._format_field(self.CRC16, crc)

        return payload

    def generate_qr_code(self, pix_key, merchant_name, merchant_city,
                        amount=None, description=None, txid=None,
                        save_path=None, return_base64=False):
        """
        Gera o QR Code PIX

        Args:
            pix_key (str): Chave PIX
            merchant_name (str): Nome do recebedor
            merchant_city (str): Cidade do recebedor
            amount (float, optional): Valor da transação
            description (str, optional): Descrição
            txid (str, optional): ID da transação
            save_path (str, optional): Caminho para salvar a imagem
            return_base64 (bool): Se deve retornar a imagem em base64

        Returns:
            str or None: Base64 da imagem se return_base64=True, senão None
        """

        # Gera o payload
        payload = self.generate_pix_payload(
            pix_key, merchant_name, merchant_city,
            amount, description, txid
        )

        # Cria o QR Code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )

        qr.add_data(payload)
        qr.make(fit=True)

        # Gera a imagem
        img = qr.make_image(fill_color="black", back_color="white")

        # Salva se especificado
        if save_path:
            img.save(save_path)
            print(f"QR Code salvo em: {save_path}")

        # Retorna em base64 se solicitado
        if return_base64:
            buffer = BytesIO()
            img.save(buffer, format='PNG')
            img_base64 = base64.b64encode(buffer.getvalue()).decode()
            return img_base64

        return payload

    def validate_pix_key(self, pix_key):
        """
        Valida diferentes tipos de chave PIX

        Args:
            pix_key (str): Chave PIX para validar

        Returns:
            tuple: (is_valid, key_type)
        """
        import re

        pix_key = pix_key.strip()

        # CPF (11 dígitos)
        if re.match(r'^\d{11}$', pix_key):
            return True, "CPF"

        # CNPJ (14 dígitos)
        if re.match(r'^\d{14}$', pix_key):
            return True, "CNPJ"

        # Email
        if re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', pix_key):
            return True, "Email"

        # Telefone (+55 11 99999-9999 ou variações)
        if re.match(r'^\+55\d{10,11}$', pix_key) or re.match(r'^\d{10,11}$', pix_key):
            return True, "Telefone"

        # Chave aleatória (UUID formato)
        if re.match(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$', pix_key):
            return True, "Chave Aleatória"

        # Chave aleatória (32 caracteres alfanuméricos)
        if re.match(r'^[0-9a-zA-Z]{32}$', pix_key):
            return True, "Chave Aleatória"

        return False, "Formato inválido"

def main():
    """Exemplo de uso do gerador de QR Code PIX"""

    # Cria o gerador
    pix_generator = PixQRCodeGenerator()

    # Exemplos de uso
    print("=== GERADOR DE QR CODE PIX ===\n")

    # Exemplo 1: PIX simples (valor em aberto)
    print("1. PIX com valor em aberto:")
    payload1 = pix_generator.generate_qr_code(
        pix_key="usuario@email.com",
        merchant_name="João Silva",
        merchant_city="São Paulo",
        save_path="pix_simples.png"
    )
    print(f"Payload: {payload1}\n")

    # Exemplo 2: PIX com valor fixo
    print("2. PIX com valor fixo:")
    payload2 = pix_generator.generate_qr_code(
        pix_key="12345678901",
        merchant_name="Maria Santos",
        merchant_city="Rio de Janeiro",
        amount=50.00,
        description="Pagamento de serviço",
        save_path="pix_valor_fixo.png"
    )
    print(f"Payload: {payload2}\n")

    # Exemplo 3: PIX com chave aleatória
    print("3. PIX com chave aleatória:")
    payload3 = pix_generator.generate_qr_code(
        pix_key="123e4567-e89b-12d3-a456-426614174000",
        merchant_name="Pedro Costa",
        merchant_city="Belo Horizonte",
        amount=25.50,
        description="Venda de produto",
        txid="VENDA001",
        save_path="pix_chave_aleatoria.png"
    )
    print(f"Payload: {payload3}\n")

    # Exemplo 4: Função interativa
    print("4. Geração interativa:")
    interactive_pix_generator()

def interactive_pix_generator():
    """Função interativa para gerar PIX"""
    pix_generator = PixQRCodeGenerator()

    print("\n--- Gerador Interativo de PIX ---")

    try:
        # Coleta dados do usuário
        while True:
            pix_key = input("Digite sua chave PIX: ").strip()
            is_valid, key_type = pix_generator.validate_pix_key(pix_key)

            if is_valid:
                print(f"✅ Chave válida ({key_type})")
                break
            else:
                print(f"❌ {key_type}. Tente novamente.")
                print("Formatos aceitos: CPF (11 dígitos), Email, Telefone, Chave Aleatória")

        name = input("Digite seu nome: ").strip()
        city = input("Digite sua cidade: ").strip()

        amount_input = input("Digite o valor (deixe vazio para valor aberto): ").strip()
        amount = None
        if amount_input:
            try:
                amount = float(amount_input.replace(',', '.'))
            except ValueError:
                print("⚠️ Valor inválido, será gerado PIX com valor em aberto")
                amount = None

        description = input("Digite uma descrição (opcional): ").strip()
        description = description if description else None

        filename = input("Nome do arquivo (ex: meu_pix.png): ").strip()
        if not filename:
            filename = "qr_code_pix.png"
        elif not filename.endswith('.png'):
            filename = f"{filename}.png"

        # Gera o QR Code
        print("\n🔄 Gerando QR Code...")
        payload = pix_generator.generate_qr_code(
            pix_key=pix_key,
            merchant_name=name,
            merchant_city=city,
            amount=amount,
            description=description,
            save_path=filename
        )

        print(f"\n✅ QR Code PIX gerado com sucesso!")
        print(f"💰 Valor: {'R$ {:.2f}'.format(amount) if amount else 'Valor em aberto'}")
        print(f"🏷️ Descrição: {description if description else 'Sem descrição'}")
        print(f"📄 Payload: {payload}")
        print(f"💾 Arquivo salvo: {filename}")
        print(f"\n📱 Agora você pode escanear o QR Code com qualquer app de banco!")

    except KeyboardInterrupt:
        print("\n👋 Operação cancelada pelo usuário.")
    except Exception as e:
        print(f"❌ Erro: {e}")

# Função adicional para testar o payload sem gerar imagem
def test_payload_only():
    """Testa apenas a geração do payload (útil para debugging)"""
    pix_generator = PixQRCodeGenerator()

    test_cases = [
        {
            "name": "PIX Simples",
            "pix_key": "teste@email.com",
            "merchant_name": "Teste",
            "merchant_city": "São Paulo"
        },
        {
            "name": "PIX com Valor",
            "pix_key": "12345678901",
            "merchant_name": "João Silva",
            "merchant_city": "Rio de Janeiro",
            "amount": 100.50
        }
    ]

    print("=== TESTE DE PAYLOADS ===")
    for i, test in enumerate(test_cases, 1):
        print(f"\n{i}. {test['name']}:")
        payload = pix_generator.generate_pix_payload(**{k: v for k, v in test.items() if k != 'name'})
        print(f"Payload: {payload}")
