import os, sys, json
from analisador_lexico import analisador_lexico

class ErroSintatico(Exception):
    pass

PREC = {'||': 1, '&&': 2, '==': 3, '!=': 3,
        '<': 4, '>': 4, '<=': 4, '>=': 4,
        '+': 5, '-': 5, '*': 6, '/': 6}
TIPOS = {'int', 'float', 'char', 'double', 'void'}

def parser(tokens):
    e = {'tokens': [t for t in tokens if t['Classe'] != 'comentário'],
         'pos': 0, 'erros': []}
    ast = programa(e)
    return len(e['erros']) == 0, ast, e['erros']

def atual(e):    return e['tokens'][e['pos']]   if e['pos']   < len(e['tokens']) else None
def proximo(e):  return e['tokens'][e['pos']+1] if e['pos']+1 < len(e['tokens']) else None
def no(tipo, **kw): return {'tipo': tipo, **kw}

def consumir(e):
    t = atual(e)
    if t: e['pos'] += 1
    return t

def casar(e, valor=None, classe=None):
    t = atual(e)
    if t and (valor is None or t['Token'] == valor) and (classe is None or t['Classe'] == classe):
        return consumir(e)
    return None

def esperar(e, valor=None, classe=None, desc=None):
    t = casar(e, valor, classe)
    if t: return t
    t = atual(e)
    d = desc or valor or classe or "token"
    loc = f"linha {t['Linha']}, coluna {t['Coluna']}" if t else "fim de arquivo"
    achei = f"'{t['Token']}'" if t else "EOF"
    e['erros'].append(f"Erro Sintático: esperava {d}, encontrou {achei} em {loc}.")
    raise ErroSintatico()

def eh_atr(e):
    a, p = atual(e), proximo(e)
    return bool(a and a['Classe'] == 'identificador' and p and p['Token'] == '=')

def modo_panico(e):
    while atual(e):
        t = atual(e)
        if t['Token'] == ';': consumir(e); return
        if t['Token'] in TIPOS or t['Token'] in ('if', 'while', 'for', '{', '}'): return
        consumir(e)

def programa(e):
    cmds = []
    while atual(e):
        c = comando(e)
        if c: cmds.append(c)
    return no('programa', comandos=cmds)

def comando(e):
    t = atual(e)
    if not t: return None
    try:
        if t['Token'] == '{':      return bloco(e)
        if t['Token'] in TIPOS:    return declaracao(e)
        if t['Token'] == 'if':     return condicao(e)
        if t['Token'] == 'while':  return rep_while(e)
        if t['Token'] == 'for':    return rep_for(e)
        if t['Token'] == ';':      consumir(e); return no('vazio')
        if eh_atr(e):              return atribuicao(e)
        expr = expressao(e); esperar(e, ';')
        return no('expressao_stmt', expr=expr)
    except ErroSintatico:
        modo_panico(e); return None

def bloco(e):
    esperar(e, '{')
    cmds = []
    while atual(e) and atual(e)['Token'] != '}':
        c = comando(e)
        if c: cmds.append(c)
    esperar(e, '}')
    return no('bloco', comandos=cmds)

def declaracao(e):
    tipo = consumir(e)['Token']
    vars_ = []
    while True:
        nome = esperar(e, classe='identificador', desc="nome de variável")['Token']
        val = expressao(e) if casar(e, '=') else None
        vars_.append({'nome': nome, 'valor': val})
        if not casar(e, ','): break
    esperar(e, ';')
    return no('declaracao', tipo_var=tipo, variaveis=vars_)

def atr_sem_pv(e):
    nome = consumir(e)['Token']
    esperar(e, '=')
    return no('atribuicao', alvo=nome, valor=expressao(e))

def atribuicao(e):
    a = atr_sem_pv(e); esperar(e, ';'); return a

def condicao(e):
    esperar(e, 'if'); esperar(e, '(')
    cond = expressao(e); esperar(e, ')')
    entao = comando(e)
    senao = comando(e) if casar(e, 'else') else None
    return no('if', cond=cond, entao=entao, senao=senao)

def rep_while(e):
    esperar(e, 'while'); esperar(e, '(')
    cond = expressao(e); esperar(e, ')')
    return no('while', cond=cond, corpo=comando(e))

def rep_for(e):
    esperar(e, 'for'); esperar(e, '(')
    if not atual(e) or atual(e)['Token'] == ';':
        init = None; esperar(e, ';')
    elif atual(e)['Token'] in TIPOS:
        init = declaracao(e)
    elif eh_atr(e):
        init = atribuicao(e)
    else:
        init = no('expressao_stmt', expr=expressao(e)); esperar(e, ';')
    cond = expressao(e) if atual(e) and atual(e)['Token'] != ';' else None
    esperar(e, ';')
    if not atual(e) or atual(e)['Token'] == ')':
        incr = None
    else:
        incr = atr_sem_pv(e) if eh_atr(e) else expressao(e)
    esperar(e, ')')
    return no('for', init=init, cond=cond, incr=incr, corpo=comando(e))

def expressao(e, prec_min=1):
    esq = unaria(e)
    while True:
        t = atual(e)
        if not t or t['Token'] not in PREC or PREC[t['Token']] < prec_min:
            return esq
        op = consumir(e)['Token']
        esq = no('op_binaria', op=op, esq=esq, dir=expressao(e, PREC[op] + 1))

def unaria(e):
    if atual(e) and atual(e)['Token'] in ('+', '-'):
        op = consumir(e)['Token']
        return no('op_unaria', op=op, operando=unaria(e))
    return primario(e)

def primario(e):
    t = atual(e)
    if not t:
        e['erros'].append("Erro Sintático: fim de arquivo, esperava expressão.")
        raise ErroSintatico()
    if t['Classe'] == 'identificador':
        consumir(e); nome = t['Token']
        if atual(e) and atual(e)['Token'] == '(':
            consumir(e); args = []
            if atual(e) and atual(e)['Token'] != ')':
                args.append(expressao(e))
                while casar(e, ','): args.append(expressao(e))
            esperar(e, ')')
            return no('chamada', nome=nome, args=args)
        return no('identificador', nome=nome)
    if t['Classe'] in ('numero', 'literal'):
        consumir(e); return no(t['Classe'], valor=t['Token'])
    if t['Token'] == '(':
        consumir(e); x = expressao(e); esperar(e, ')'); return x
    e['erros'].append(f"Erro Sintático: esperava expressão, encontrou '{t['Token']}' em linha {t['Linha']}, coluna {t['Coluna']}.")
    raise ErroSintatico()

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Uso: python parser.py <arquivo.c>"); sys.exit(1)
    arquivo = sys.argv[1]
    tokens, erros_lex = analisador_lexico(arquivo)
    if tokens is None:
        for x in erros_lex: print(x)
        sys.exit(1)
    if erros_lex:
        print("Erros léxicos — parser não executou:")
        for x in erros_lex: print(f" - {x}")
        sys.exit(1)
    ok, ast, erros = parser(tokens)
    nome_base = os.path.splitext(os.path.basename(arquivo))[0]
    arquivo_ast = f"ast_{nome_base}.json"
    with open(arquivo_ast, 'w', encoding='utf-8') as f:
        json.dump(ast, f, indent=2, ensure_ascii=False)
    print(f"Análise sintática de '{arquivo}': {'SUCESSO' if ok else 'ERRO'}")
    for x in erros: print(f" - {x}")
    print(f"AST salva em: {arquivo_ast}")
    sys.exit(0 if ok else 1)