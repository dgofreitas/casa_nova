"""Coleta apartamentos à venda no Itacorubi, Santa Mônica, Parque São Jorge e Córrego Grande
com os mesmos leitores do crawler (crawler/fontes.py), só trocando o tipo de imóvel
nas buscas. Não mexe no site nem no histórico do crawler.

Uso:  python avaliacao/apartamentos.py [saida.json]
"""
import json
import os
import re
import sys
import time
import traceback

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "crawler"))

from comum import Http, bairro_oficial, num, sem_acento  # noqa: E402
import fontes  # noqa: E402
from detalhes import extrair_descricao  # noqa: E402

VAZIO = "<html></html>"

# Troca "casa" por "apartamento" nas URLs de busca de cada leitor.
TROCAS = [
    ("/imoveis/a-venda/casa+casa-de-condominio+sobrado/", "/imoveis/a-venda/apartamento/"),   # Kenlo
    ("tipoImovel=casa", "tipoImovel=apartamento"),                                          # Auxiliadora
    ("/venda/casa/", "/venda/apartamento/"),                                                # Brognoli
    ("/casas-a-venda/", "/apartamentos-a-venda/"),                                          # Chaves na Mão
    ("casa+casa-de-condominio+casa-geminada+sobrado", "apartamento"),                       # Seiter
    (re.compile(r"tipo=Casa$"), "tipo=Apartamento"),                                       # Cesar Vaz
]
# buscas que ficam redundantes depois da troca (devolvem página vazia)
PULAR = ["/venda/casa-em-condominio/", "tipo=Casa+em+Condominio", "tipo=Sobrado"]


class HttpApto(Http):
    def get(self, url, **kw):
        for a, b in TROCAS:
            url = a.sub(b, url) if hasattr(a, "sub") else url.replace(a, b)
        return super().get(url, **kw)

    def html(self, url, **kw):
        if any(p in url for p in PULAR):
            return VAZIO
        return super().html(url, **kw)


# leitores sem filtro de tipo na URL já trazem tudo; os de tipo fixo por id (OnLiving, Duda) ficam de fora
USAR = ["daga", "quadra", "bella", "invista", "ponte", "lideranca", "smolka", "trindade", "masvi",
        "kws", "auxiliadora", "cesarvaz", "brognoli", "seiter", "gralha", "chavesnamao"]


def eh_apto(x):
    base = sem_acento((x.get("categoria") or "") + " " + (x.get("titulo") or "")[:60])
    if re.search(r"apart|cobertura|\bapto\b|garden|duplex|flat", base):
        if re.search(r"comercial|sala\b|terreno", sem_acento(x.get("categoria") or "")):
            return False
        return True
    return False


def main():
    saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "dados", "apartamentos.json")
    http = HttpApto(espera=0.8)
    todos, log = [], {}
    for chave in USAR:
        if chave not in fontes.FONTES:
            log[chave] = "leitor não existe neste branch"
            continue
        nome, ler = fontes.FONTES[chave]
        t0 = time.time()
        try:
            itens = ler(http)
        except Exception as e:
            log[chave] = f"erro: {e}"
            traceback.print_exc()
            continue
        bons = 0
        for x in itens:
            if not eh_apto(x):
                continue
            b = bairro_oficial(" ".join(str(x.get(k) or "") for k in ("bairro", "endereco", "titulo")))
            if not b:
                continue
            x.update(fonte=chave, imobiliaria=nome, bairroOficial=b)
            todos.append(x)
            bons += 1
        log[chave] = f"{len(itens)} anúncios, {bons} apartamentos nos bairros ({time.time() - t0:.0f}s)"
        print(chave, log[chave], flush=True)

    # descrição dos anúncios com tamanho parecido (60 a 180 m²) para a análise
    alvo = [x for x in todos if (num(x.get("area")) or 0) and 60 <= num(x["area"]) <= 180]
    print(f"descrições: {len(alvo)} anúncios", flush=True)
    for i, x in enumerate(alvo):
        try:
            x["descricao"] = extrair_descricao(http.html(x["link"]))
        except Exception as e:
            x["descricaoErro"] = str(e)[:200]
        if i % 25 == 0:
            print("  ", i, flush=True)

    os.makedirs(os.path.dirname(saida) or ".", exist_ok=True)
    with open(saida, "w", encoding="utf-8") as f:
        json.dump({"geradoEm": time.strftime("%Y-%m-%d %H:%M"), "fontes": log, "itens": todos},
                  f, ensure_ascii=False, indent=1)
    print("salvo", saida, len(todos))


if __name__ == "__main__":
    main()
