import os
import PySimpleGUI as sg
import shutil
import subprocess
import time
import logging
from typing import Any, cast


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


QUALIDADES_COMPRESSAO = ["screen", "ebook", "printer", "prepress", "default"]


def opcoes_qualidade_numeradas():
    """Retorna opções de qualidade no formato 'indice - nome'."""
    return [
        f"{indice} - {qualidade}"
        for indice, qualidade in enumerate(QUALIDADES_COMPRESSAO)
    ]


def extrair_qualidade(valor_combo):
    """Converte o valor selecionado no combo para a chave de qualidade do Ghostscript."""
    if not valor_combo:
        return "printer"

    partes = str(valor_combo).split(" - ", 1)
    if len(partes) == 2 and partes[1] in QUALIDADES_COMPRESSAO:
        return partes[1]

    if str(valor_combo) in QUALIDADES_COMPRESSAO:
        return str(valor_combo)

    return "printer"


def encontrar_diretorio_ghostscript():
    """Função para encontrar o diretório do executável do Ghostscript."""
    # Lista de possíveis nomes de executáveis do Ghostscript
    nomes_ghostscript = ["gs", "gswin32", "gswin64"]

    # Iterar sobre cada nome na lista de possíveis executáveis
    for nome_ghostscript in nomes_ghostscript:
        # Verificar se o executável está disponível no PATH do sistema
        diretorio_ghostscript = shutil.which(nome_ghostscript)
        # Se encontrado, retornar o caminho completo do executável
        if diretorio_ghostscript:
            return diretorio_ghostscript

    # Se nenhum executável for encontrado, levanta uma exceção com uma mensagem de erro
    raise FileNotFoundError(
        f"Nenhum executável do GhostScript foi encontrado ({'/'.join(nomes_ghostscript)})"
    )


def barra_progresso(percentual, largura=24):
    """Monta barra de progresso textual para logs."""
    preenchido = int((percentual / 100) * largura)
    preenchido = max(0, min(largura, preenchido))
    vazio = largura - preenchido
    return "[" + ("#" * preenchido) + ("-" * vazio) + "]"


def comprimir_pdf(
    caminho_entrada,
    caminho_saida,
    qualidade="printer",
    callback_progresso=None,
    callback_heartbeat=None,
):
    """Função para comprimir um PDF usando a biblioteca Ghostscript do Python."""

    # Encontrar o executável do Ghostscript
    gs = encontrar_diretorio_ghostscript()

    tamanho_inicial = os.path.getsize(caminho_entrada)

    args = [
        gs,
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.4",
        f"-dPDFSETTINGS=/{qualidade}",
        "-dNOPAUSE",
        "-dQUIET",
        "-dBATCH",
        f"-sOutputFile={caminho_saida}",
        caminho_entrada,
    ]

    try:
        processo = subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )

        nome_arquivo = os.path.basename(caminho_entrada)
        ultimo_percentual_logado = -1
        proximo_heartbeat = time.monotonic() + 20

        while processo.poll() is None:
            time.sleep(0.5)

            tamanho_parcial = 0
            if os.path.exists(caminho_saida):
                tamanho_parcial = os.path.getsize(caminho_saida)

            percentual = 0
            if tamanho_inicial > 0:
                percentual = int((tamanho_parcial / tamanho_inicial) * 100)
                percentual = max(0, min(99, percentual))

            if percentual != ultimo_percentual_logado:
                logger.info(
                    "%s %s %d%%",
                    nome_arquivo,
                    barra_progresso(percentual),
                    percentual,
                )
                if callback_progresso:
                    callback_progresso(percentual)
                ultimo_percentual_logado = percentual

            agora = time.monotonic()
            if agora >= proximo_heartbeat:
                if callback_heartbeat:
                    callback_heartbeat(percentual)
                proximo_heartbeat += 20

        stderr = ""
        if processo.stderr is not None:
            stderr = processo.stderr.read().strip()

        if processo.returncode != 0:
            raise RuntimeError(stderr or "Ghostscript finalizou com erro.")

        logger.info("%s %s 100%%", nome_arquivo, barra_progresso(100))
        if callback_progresso:
            callback_progresso(100)

        tamanho_final = os.path.getsize(caminho_saida)
        razao = 0 if tamanho_inicial == 0 else 1 - (tamanho_final / tamanho_inicial)

        return caminho_saida, razao, tamanho_final / 1000000, None
    except Exception as e:
        return None, None, None, str(e)


def separar_caminhos_arquivos(caminhos):
    """Converte a string retornada pelo GUI em uma lista de caminhos."""
    if not caminhos:
        return []

    caminhos = caminhos.strip()
    if not caminhos:
        return []

    return [caminho.strip() for caminho in caminhos.split(";") if caminho.strip()]


def gerar_caminho_saida(caminho_entrada, diretorio_saida):
    """Gera o caminho de saída para cada PDF processado."""
    base = os.path.splitext(os.path.basename(caminho_entrada))[0]
    nome_arquivo_saida = f"{base}_comprimido.pdf"

    if diretorio_saida:
        return os.path.join(diretorio_saida, nome_arquivo_saida)

    return os.path.join(os.path.dirname(caminho_entrada), nome_arquivo_saida)


def atualizar_elemento(janela, chave, *args, **kwargs):
    """Atualiza elementos da janela sem depender de tipagem estática do PySimpleGUI."""
    elemento = janela[chave]
    if elemento is not None:
        any_elemento = cast(Any, elemento)
        any_elemento.update(*args, **kwargs)


def atualizar_progresso(janela, valor, maximo=None):
    """Atualiza a barra de progresso com segurança."""
    barra = janela["progresso"]
    if barra is not None:
        any_barra = cast(Any, barra)
        if maximo is not None:
            any_barra.update_bar(valor, max=maximo)
        else:
            any_barra.update_bar(valor)


def adicionar_log(janela, mensagem):
    """Escreve uma linha no log de processamento."""
    log = janela["log"]
    if log is not None:
        any_log = cast(Any, log)
        any_log.print(mensagem)


def criar_interface():
    """Função para criar a interface gráfica."""
    layout = [
        [
            sg.Text("Arquivos PDF de entrada:"),
            sg.InputText(key="caminhos_entrada"),
            sg.FilesBrowse(file_types=(("PDF Files", "*.pdf"),)),
        ],
        [
            sg.Text("Diretório de saída (opcional):"),
            sg.InputText(key="diretorio_saida"),
            sg.FolderBrowse(),
        ],
        [
            sg.Text("Qualidade de compressão:"),
            sg.Combo(
                opcoes_qualidade_numeradas(),
                default_value="2 - printer",
                key="qualidade",
            ),
        ],
        [
            sg.Text("Arquivos por lote (N):"),
            sg.Spin(
                [i for i in range(1, 51)],
                initial_value=5,
                key="tamanho_lote",
                size=(6, 1),
            ),
        ],
        [sg.ProgressBar(1, orientation="h", size=(45, 18), key="progresso")],
        [sg.Text("Aguardando processamento...", key="status")],
        [
            sg.Multiline(
                "",
                key="log",
                size=(80, 12),
                autoscroll=True,
                disabled=True,
            )
        ],
        [sg.Button("Comprimir PDF"), sg.Button("Cancelar")],
    ]

    janela = sg.Window("Compressor de PDF", layout)

    while True:
        evento, valores = janela.read()
        if evento == sg.WIN_CLOSED or evento == "Cancelar":
            break
        elif evento == "Comprimir PDF":
            caminhos_entrada = separar_caminhos_arquivos(valores["caminhos_entrada"])
            diretorio_saida = valores["diretorio_saida"].strip()
            qualidade = extrair_qualidade(valores["qualidade"])
            tamanho_lote = int(valores["tamanho_lote"])

            atualizar_elemento(janela, "log", "")

            if not caminhos_entrada:
                sg.popup_error("Erro: selecione ao menos um arquivo PDF de entrada.")
                continue

            if diretorio_saida and not os.path.isdir(diretorio_saida):
                sg.popup_error(
                    f'Erro: o diretório de saída "{diretorio_saida}" não existe.'
                )
                continue

            arquivos_invalidos = []
            for caminho_entrada in caminhos_entrada:
                if not os.path.isfile(caminho_entrada):
                    arquivos_invalidos.append(
                        f'"{caminho_entrada}" não é um arquivo ou não existe.'
                    )
                elif not caminho_entrada.lower().endswith(".pdf"):
                    arquivos_invalidos.append(
                        f'"{caminho_entrada}" não é um arquivo PDF.'
                    )

            if arquivos_invalidos:
                sg.popup_error("Erros de validação:\n" + "\n".join(arquivos_invalidos))
                continue

            total_arquivos = len(caminhos_entrada)
            total_lotes = (total_arquivos + tamanho_lote - 1) // tamanho_lote
            processados = 0
            sucessos = 0
            falhas = 0

            atualizar_progresso(janela, 0, maximo=total_arquivos)
            atualizar_elemento(
                janela,
                "status",
                f"Iniciando processamento de {total_arquivos} arquivo(s)...",
            )
            janela.refresh()

            for indice_lote in range(total_lotes):
                inicio = indice_lote * tamanho_lote
                fim = min(inicio + tamanho_lote, total_arquivos)
                lote = caminhos_entrada[inicio:fim]

                adicionar_log(
                    janela,
                    f"Lote {indice_lote + 1}/{total_lotes}: processando {len(lote)} arquivo(s)...",
                )
                janela.refresh()

                for caminho_entrada in lote:
                    print(f"Processando arquivo: {os.path.basename(caminho_entrada)}")
                    caminho_saida = gerar_caminho_saida(
                        caminho_entrada, diretorio_saida
                    )

                    if os.path.abspath(caminho_entrada) == os.path.abspath(
                        caminho_saida
                    ):
                        dir_saida_final = os.path.dirname(caminho_saida)
                        nome_arquivo_saida = (
                            os.path.splitext(os.path.basename(caminho_saida))[0]
                            + "_comprimido.pdf"
                        )
                        caminho_saida = os.path.join(
                            dir_saida_final, nome_arquivo_saida
                        )

                    nome_entrada = os.path.basename(caminho_entrada)
                    percentual_arquivo = 0

                    def callback_progresso(percentual):
                        nonlocal percentual_arquivo
                        percentual_arquivo = percentual
                        atualizar_elemento(
                            janela,
                            "status",
                            f"Processando {processados + 1}/{total_arquivos}: {nome_entrada} ({percentual}%)",
                        )
                        janela.refresh()

                    def callback_heartbeat(percentual):
                        atualizar_elemento(
                            janela,
                            "status",
                            f"Em andamento ({processados + 1}/{total_arquivos}): {nome_entrada} ({percentual}%)",
                        )
                        janela.refresh()

                    caminho, razao, tamanho_final, erro = comprimir_pdf(
                        caminho_entrada,
                        caminho_saida,
                        qualidade,
                        callback_progresso=callback_progresso,
                        callback_heartbeat=callback_heartbeat,
                    )

                    processados += 1
                    atualizar_progresso(janela, processados)
                    atualizar_elemento(
                        janela,
                        "status",
                        f"Processando... {processados}/{total_arquivos} arquivo(s)",
                    )

                    if caminho:
                        sucessos += 1
                        adicionar_log(
                            janela,
                            f"OK: {os.path.basename(caminho_entrada)} -> {os.path.basename(caminho)} "
                            f"({razao:.0%}, {tamanho_final:.5f} MB)",
                        )
                    else:
                        falhas += 1
                        adicionar_log(
                            janela,
                            f"ERRO: {os.path.basename(caminho_entrada)} ({erro})",
                        )

                    janela.refresh()

            atualizar_elemento(
                janela,
                "status",
                f"Concluído: {sucessos} sucesso(s), {falhas} falha(s), total {total_arquivos}.",
            )
            sg.popup(
                "Processamento finalizado",
                f"Total de arquivos: {total_arquivos}\n"
                f"Sucessos: {sucessos}\n"
                f"Falhas: {falhas}",
            )

    janela.close()


if __name__ == "__main__":
    criar_interface()
