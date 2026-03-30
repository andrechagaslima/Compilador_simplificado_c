import re
import sys

def analisador_lexico(caminho_arquivo):
    try:
        with open(caminho_arquivo, 'r', encoding='utf-8') as f:
            codigo_fonte = f.read()
    except FileNotFoundError:
        return None, [f"Erro: O arquivo '{caminho_arquivo}' não foi encontrado."]

    especificacao_tokens = [
        ('COMENTARIO',   r'//[^\n]*|/\*[\s\S]*?\*/'),
        ('LITERAL',      r'\"(?:\\.|[^\"\\])*\"'),                   
        ('NUMERO',       r'\b\d+(\.\d+)?([eE][+-]?\d+)?\b'),
        ('ID',           r'[a-zA-Z_][a-zA-Z_0-9]*'),
        ('OPERADOR',     r'==|!=|<=|>=|&&|\|\||\+\+|--|\+|-|\*|/|<|>|='),
        ('SEPARADOR',    r'[;,\(\)\{\}\[\]\.#]'),
        ('NOVALINHA',    r'\n'),
        ('ESPACO',       r'[ \t\r]+'),
        ('ERRO',         r'.'),
    ]

    palavras_reservadas = {
        'auto', 'break', 'case', 'char', 'const', 'continue', 
        'default', 'do', 'double', 'else', 'float', 'for', 'if',
        'int', 'return', 'struct', 'switch', 'void', 'while'
    }

    tok_regex = '|'.join('(?P<%s>%s)' % pair for pair in especificacao_tokens)
    linha_atual = 1
    inicio_linha = 0
    cod = 0
    
    lista_tokens = []
    lista_erros = [] 
    
    pilha_delimitadores = []
    pares = {')': '(', '}': '{', ']': '['}

    for mo in re.finditer(tok_regex, codigo_fonte):
        tipo = mo.lastgroup
        valor = mo.group()
        coluna = mo.start() - inicio_linha + 1

        if tipo == 'NOVALINHA':
            inicio_linha = mo.end()
            linha_atual += 1
            continue
        elif tipo == 'ESPACO':
            continue
        elif tipo == 'ID':
            if valor in palavras_reservadas:
                tipo = 'palavra reservada'
            else:
                tipo = 'identificador'
        elif tipo == 'ERRO':
            tipo = 'erro léxico'
            lista_erros.append(f"Erro Léxico: Caractere inválido '{valor}' na linha {linha_atual}, coluna {coluna}.")
        else:
            tipo = tipo.lower()
            if tipo == 'comentario': 
                tipo = 'comentário'
            
            if tipo == 'separador':
                if valor in '({[':
                    pilha_delimitadores.append((valor, linha_atual, coluna))
                elif valor in ')}]':
                    if not pilha_delimitadores:
                        lista_erros.append(f"Erro de Delimitador: Fechamento '{valor}' inesperado na linha {linha_atual}, coluna {coluna}.")
                    else:
                        ultimo_aberto, lin_abertura, col_abertura = pilha_delimitadores.pop()
                        if ultimo_aberto != pares[valor]:
                            lista_erros.append(f"Erro de Delimitador: Esperava fechar '{ultimo_aberto}' (aberto na linha {lin_abertura}), mas encontrou '{valor}' na linha {linha_atual}, coluna {coluna}.")

        lista_tokens.append({
            'Cod': cod,
            'Token': valor,
            'Classe': tipo,
            'Linha': linha_atual,
            'Coluna': coluna
        })
        cod += 1

        if tipo == 'comentário':
            novas_linhas = valor.count('\n')
            if novas_linhas > 0:
                linha_atual += novas_linhas
                inicio_linha = mo.start() + valor.rfind('\n') + 1

    while pilha_delimitadores:
            ultimo_aberto, lin_abertura, col_abertura = pilha_delimitadores.pop()
            lista_erros.append(f"Erro de Delimitador: Fim de arquivo inesperado. O delimitador '{ultimo_aberto}' aberto na linha {lin_abertura}, coluna {col_abertura} não foi fechado.")

    return lista_tokens, lista_erros

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Uso incorreto.")
        print("Execute no terminal: python lexer.py <caminho_para_o_arquivo.c>")
        sys.exit(1)
        
    arquivo_entrada = sys.argv[1]
    
    nome_base = arquivo_entrada.split('.')[0]
    arquivo_saida = f"saida_{nome_base}.txt"
    
    tokens, erros = analisador_lexico(arquivo_entrada)
    
    if tokens is not None:
        with open(arquivo_saida, 'w', encoding='utf-8') as f_out:
            f_out.write(f"{'Cod':<5} | {'Token':<20} | {'Classe':<18} | {'Linha':<5} | {'Coluna'}\n")
            f_out.write("-" * 70 + "\n")
            
            for t in tokens:
                token_display = t['Token'].replace('\n', '\\n')
                if len(token_display) > 17:
                    token_display = token_display[:14] + "..."
                    
                f_out.write(f"{t['Cod']:<5} | {token_display:<20} | {t['Classe']:<18} | {t['Linha']:<5} | {t['Coluna']}\n")
        
        print(f"Tokens foram salvos no arquivo: {arquivo_saida}\n")
    
    if erros:
        for erro in erros:
            print(f" - {erro}")
    