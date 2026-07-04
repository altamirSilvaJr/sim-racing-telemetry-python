import os
from PIL import Image

def recortar_por_coordenadas(caminho_imagem, x_inicio, y_inicio, x_fim, y_fim, nome_arquivo_saida=None):
    """
    Recorta uma imagem com base nas coordenadas fornecidas.
    
    :param caminho_imagem: Caminho para a imagem original.
    :param x_inicio: Coordenada X do ponto superior esquerdo.
    :param y_inicio: Coordenada Y do ponto superior esquerdo.
    :param x_fim: Coordenada X do ponto inferior direito.
    :param y_fim: Coordenada Y do ponto inferior direito.
    :param nome_arquivo_saida: (Opcional) Nome do arquivo para salvar o recorte.
    """
    try:
        # Abre a imagem original
        img = Image.open(caminho_imagem)
        
        # Validação básica de coordenadas para garantir que formem um retângulo válido
        if x_inicio >= x_fim or y_inicio >= y_fim:
            print("Erro: As coordenadas de início (x,y) devem ser menores que as de fim.")
            return

        # Validação para não tentar cortar fora dos limites da imagem
        largura_max, altura_max = img.size
        if x_fim > largura_max or y_fim > altura_max:
            print(f"Aviso: Coordenadas de fim ({x_fim}, {y_fim}) ultrapassam o tamanho da imagem ({largura_max}x{altura_max}). O corte será ajustado.")
            x_fim = min(x_fim, largura_max)
            y_fim = min(y_fim, altura_max)

        # A tupla de corte no Pillow segue a ordem: (esquerda, topo, direita, base)
        caixa_corte = (x_inicio, y_inicio, x_fim, y_fim)
        
        # Realiza o corte
        pedaco = img.crop(caixa_corte)
        
        # Gera um nome de arquivo automático caso nenhum seja fornecido
        if nome_arquivo_saida is None:
            nome_base, extensao = os.path.splitext(caminho_imagem)
            # Nomeia o arquivo com as coordenadas para facilitar a identificação
            nome_arquivo_saida = f"{nome_base}_corte_{x_inicio}x{y_inicio}_ate_{x_fim}x{y_fim}{extensao}"
            
        # Salva a imagem recortada
        pedaco.save(nome_arquivo_saida)
        
        largura_corte = x_fim - x_inicio
        altura_corte = y_fim - y_inicio
        print(f"Recorte salvo: '{nome_arquivo_saida}' (Dimensões: {largura_corte}x{altura_corte})")

    except FileNotFoundError:
        print(f"Erro: O arquivo '{caminho_imagem}' não foi encontrado.")
    except Exception as e:
        print(f"Ocorreu um erro inesperado: {e}")

# --- Como usar ---
caminho = 'flags.png'

# Exemplo de uso: 
# Digamos que você queira cortar um pedaço que começa no pixel 100 (X) e 50 (Y),
# e termina no pixel 500 (X) e 350 (Y).
x_inicial = 1180
y_inicial = 600
x_final = 1500
y_final = 950

recortar_por_coordenadas(caminho, x_inicial, y_inicial, x_final, y_final)