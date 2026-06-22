import os, sys, json
from analisador_lexico import analisador_lexico

class ErroSintatico(Exception):
    pass

PREC = {'||': 1, '&&': 2, '==': 3, '!=': 3,
        '<': 4, '>': 4, '<=': 4, '>=': 4,
        '+': 5, '-': 5, '*': 6, '/': 6}
TIPOS = {'int', 'float', 'char', 'double', 'void'}

NUMERICOS = {'char', 'int', 'float', 'double'}      
RANK = {'char': 1, 'int': 2, 'float': 3, 'double': 4}  
ARIT  = {'+', '-', '*', '/'}
COMP  = {'<', '>', '<=', '>='}
IGUAL = {'==', '!='}
LOGIC = {'&&', '||'}

def parser(tokens):
    e = {'tokens': [t for t in tokens if t['Classe'] != 'comentário'],
         'pos': 0, 'erros': [],
         'tab_simbolos': [{}],          
         'erros_semanticos': [],
         'avisos': []}
    ast = programa(e)
    ok = not e['erros'] and not e['erros_semanticos']
    return ok, ast, e['erros'], e['erros_semanticos'], e['avisos']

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

def entrar_escopo(e): e['tab_simbolos'].append({})
def sair_escopo(e):   e['tab_simbolos'].pop()

def declarar(e, nome, tipo, tok):
    escopo = e['tab_simbolos'][-1]
    if nome in escopo:
        ant = escopo[nome]
        erro_sem(e, f"'{nome}' já foi declarada neste escopo (declaração anterior na linha {ant['linha']})", tok)
    else:
        escopo[nome] = {'tipo': tipo, 'linha': tok['Linha'], 'coluna': tok['Coluna']}

def buscar(e, nome):
    for escopo in reversed(e['tab_simbolos']):   
        if nome in escopo:
            return escopo[nome]
    return None

def erro_sem(e, msg, tok):
    loc = f"linha {tok['Linha']}, coluna {tok['Coluna']}" if tok else "local desconhecido"
    e['erros_semanticos'].append(f"Erro Semântico: {msg}, em {loc}.")

def aviso(e, msg, tok):
    loc = f"linha {tok['Linha']}, coluna {tok['Coluna']}" if tok else "local desconhecido"
    e['avisos'].append(f"Aviso: {msg}, em {loc}.")

def tipo_no(n):
    return n.get('tipo_expr') if isinstance(n, dict) else None

def tipo_binario(e, op, te, td, tok):
    if op in ARIT:
        if te is None or td is None: return None
        if te in NUMERICOS and td in NUMERICOS:
            return max((te, td), key=lambda t: RANK[t])   
        erro_sem(e, f"operador '{op}' não pode ser aplicado a operandos do tipo '{te}' e '{td}'", tok)
        return None
    
    if te is None or td is None: return 'int'
    if op in COMP:
        if not (te in NUMERICOS and td in NUMERICOS):
            erro_sem(e, f"operador '{op}' exige operandos numéricos, mas recebeu '{te}' e '{td}'", tok)
    elif op in IGUAL:
        if not ((te in NUMERICOS and td in NUMERICOS) or (te == 'string' and td == 'string')):
            erro_sem(e, f"operador '{op}' não pode comparar '{te}' com '{td}'", tok)
    elif op in LOGIC:
        if not (te in NUMERICOS and td in NUMERICOS):
            erro_sem(e, f"operador '{op}' exige operandos numéricos, mas recebeu '{te}' e '{td}'", tok)
    return 'int'

def checar_atribuicao(e, tipo_destino, valor_node, tok):
    td, tv = tipo_destino, tipo_no(valor_node)
    if td is None or tv is None:
        return
    if td in NUMERICOS and tv in NUMERICOS:
        if RANK[tv] > RANK[td]:
            aviso(e, f"conversão de '{tv}' para '{td}' pode perder dados", tok)
        return
    if td == 'char' and tv == 'string':
        return  
    erro_sem(e, f"tipos incompatíveis: não é possível atribuir '{tv}' a '{td}'", tok)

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
    entrar_escopo(e)
    cmds = []
    try:
        while atual(e) and atual(e)['Token'] != '}':
            c = comando(e)
            if c: cmds.append(c)
        esperar(e, '}')
    finally:
        sair_escopo(e)
    return no('bloco', comandos=cmds)

def declaracao(e):
    tipo = consumir(e)['Token']
    vars_ = []
    while True:
        tok_nome = esperar(e, classe='identificador', desc="nome de variável")
        nome = tok_nome['Token']
        val = expressao(e) if casar(e, '=') else None
        if val is not None:
            checar_atribuicao(e, tipo, val, tok_nome)   
        declarar(e, nome, tipo, tok_nome)
        vars_.append({'nome': nome, 'valor': val})
        if not casar(e, ','): break
    esperar(e, ';')
    return no('declaracao', tipo_var=tipo, variaveis=vars_)

def atr_sem_pv(e):
    tok_nome = consumir(e)
    nome = tok_nome['Token']
    esperar(e, '=')
    val = expressao(e)
    sym = buscar(e, nome)
    if sym is None:
        erro_sem(e, f"'{nome}' não foi declarada", tok_nome)
    else:
        checar_atribuicao(e, sym['tipo'], val, tok_nome)
    return no('atribuicao', alvo=nome, valor=val)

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
    entrar_escopo(e)                       
    try:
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
    finally:
        sair_escopo(e)

def expressao(e, prec_min=1):
    esq = unaria(e)
    while True:
        t = atual(e)
        if not t or t['Token'] not in PREC or PREC[t['Token']] < prec_min:
            return esq
        op_tok = consumir(e); op = op_tok['Token']
        dir = expressao(e, PREC[op] + 1)
        tp = tipo_binario(e, op, tipo_no(esq), tipo_no(dir), op_tok)
        esq = no('op_binaria', op=op, esq=esq, dir=dir, tipo_expr=tp)

def unaria(e):
    if atual(e) and atual(e)['Token'] in ('+', '-'):
        op_tok = consumir(e); op = op_tok['Token']
        operando = unaria(e)
        tp = tipo_no(operando)
        if tp == 'string':
            erro_sem(e, f"operador unário '{op}' não pode ser aplicado a 'string'", op_tok)
            tp = None
        return no('op_unaria', op=op, operando=operando, tipo_expr=tp)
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
            return no('chamada', nome=nome, args=args, tipo_expr=None)
        sym = buscar(e, nome)                              
        if sym is None:
            erro_sem(e, f"'{nome}' não foi declarada", t)
            tipo_id = None
        else:
            tipo_id = sym['tipo']
        return no('identificador', nome=nome, tipo_expr=tipo_id)
    if t['Classe'] == 'numero':
        consumir(e)
        tp = 'float' if ('.' in t['Token'] or 'e' in t['Token'].lower()) else 'int'
        return no('numero', valor=t['Token'], tipo_expr=tp)
    if t['Classe'] == 'literal':
        consumir(e); return no('literal', valor=t['Token'], tipo_expr='string')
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
    ok, ast, erros_sint, erros_sem, avisos = parser(tokens)
    nome_base = os.path.splitext(os.path.basename(arquivo))[0]
    arquivo_ast = f"ast_{nome_base}.json"
    with open(arquivo_ast, 'w', encoding='utf-8') as f:
        json.dump(ast, f, indent=2, ensure_ascii=False)

    print(f"Análise sintática de '{arquivo}': {'SUCESSO' if not erros_sint else 'ERRO'}")
    for x in erros_sint: print(f" - {x}")
    print(f"Análise semântica: {'SUCESSO' if not erros_sem else 'ERRO'}")
    for x in erros_sem: print(f" - {x}")
    if avisos:
        print("Warnings:")
        for x in avisos: print(f" - {x}")
    print(f"AST salva em: {arquivo_ast}")
    sys.exit(0 if ok else 1)