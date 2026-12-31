"""Every sentence shown to the user, in English and European Portuguese."""
import os
import re
import subprocess
import sys

from . import config

LANGS = ("en", "pt")

MESSAGES = {
    # help
    "about": ("Sign and verify PDFs with Chave Móvel Digital, through the official Autenticação.gov app.",
              "Assina e verifica PDFs com a Chave Móvel Digital, através da app oficial Autenticação.gov."),
    "h_commands": ("commands", "comandos"),
    "h_default": ("With no command, `assinar FILES` signs them.", "Sem comando, `assinar FICHEIROS` assina-os."),
    "h_sign": ("sign PDFs", "assina PDFs"),
    "h_verify": ("check the signatures in PDFs", "verifica as assinaturas de PDFs"),
    "h_doctor": ("check that everything needed is in place", "confirma que está tudo pronto para assinar"),
    "h_config": ("show or change settings", "mostra ou muda as definições"),
    "h_paths": ("PDFs, or folders with PDFs", "PDFs ou pastas com PDFs"),
    "h_recursive": ("include subfolders", "inclui as subpastas"),
    "h_output": ("output folder (default: `signed` next to the PDFs)",
                 "pasta de destino (por omissão, `signed` ao lado dos PDFs)"),
    "h_reason": ("reason recorded in the signature", "motivo registado na assinatura"),
    "h_location": ("location recorded in the signature", "local registado na assinatura"),
    "h_timestamp": ("add a timestamp and check that it is there", "pede selo temporal e confirma que lá está"),
    "h_window": ("use the app's own window instead of the terminal", "usa a janela da app em vez do terminal"),
    "h_dry": ("show what would be signed and stop", "mostra o que ia assinar e termina"),
    "h_json": ("print the result as JSON", "escreve o resultado em JSON"),
    "h_lang": ("language of the messages", "língua das mensagens"),
    "h_setup": ("save your phone number and PIN once; Touch ID unlocks the PIN",
                "guarda o telemóvel e o PIN uma só vez; o PIN abre com Touch ID"),
    "h_forget_pin": ("delete the saved PIN", "apaga o PIN guardado"),
    "h_set_phone": ("ask for your phone number and save it", "pede o número de telemóvel e guarda-o"),
    "h_forget_phone": ("delete the saved phone number", "apaga o número de telemóvel guardado"),
    "h_set_lang": ("save the language", "guarda a língua"),
    "h_help": ("show this help", "mostra esta ajuda"),
    "h_version": ("show the version", "mostra a versão"),
    # signing
    "to_sign": ("to sign", "para assinar"),
    "already": ("already signed", "já assinado"),
    "output": ("output", "destino"),
    "failed": ("FAILED", "FALHOU"),
    "ok": ("ok", "ok"),
    "steps": ("\nAutenticação.gov is opening, which can take half a minute. In its window:\n"
              "  1. check the PDFs and where the seal goes;\n"
              "  2. choose «Assinar com Chave Móvel Digital», then enter your number and PIN;\n"
              "  3. approve in the Autenticação.gov app on your phone, or ask for an SMS and type the code.",
              "\nA Autenticação.gov está a abrir, o que pode demorar meio minuto. Na janela dela:\n"
              "  1. confere os PDFs e a posição do selo;\n"
              "  2. escolhe «Assinar com Chave Móvel Digital» e põe o número e o PIN;\n"
              "  3. aprova na app Autenticação.gov do telemóvel, ou pede um SMS e escreve o código."),
    "ask_pin": ("Signature PIN (entering it signs the PDFs above): ",
                "PIN de assinatura (ao escrevê-lo, assinas os PDFs acima): "),
    "touch_id": ("sign {count} PDF(s) with Chave Móvel Digital", "assinar {count} PDF(s) com a Chave Móvel Digital"),
    "no_touch_id": ("Touch ID did not unlock the saved PIN.", "O Touch ID não abriu o PIN guardado."),
    "setup_hint": ("To use Touch ID instead of typing it: assinar config --setup",
                   "Para usares o Touch ID em vez de o escrever: assinar definicoes --configurar"),
    "ask_pin_setup": ("Signature PIN, to be saved behind Touch ID: ",
                      "PIN de assinatura, para guardar atrás do Touch ID: "),
    "ask_pin_again": ("The same PIN again: ", "O mesmo PIN outra vez: "),
    "pin_saved": ("PIN saved. From now on, Touch ID replaces it.",
                  "PIN guardado. A partir de agora, basta o Touch ID."),
    "t_opening": ("Preparing the signature in the background…", "A preparar a assinatura em segundo plano…"),
    "t_approve": ("Approve on your phone. Or type the 6-digit code here; `s` sends it by SMS.",
                  "Aprova no telemóvel. Ou escreve aqui o código de 6 dígitos; `s` envia-o por SMS."),
    "t_code_sms": ("SMS requested. Type the 6-digit code:", "SMS pedido. Escreve o código de 6 dígitos:"),
    "t_code_help": ("Type the 6 digits, or `s` for an SMS.", "Escreve os 6 dígitos, ou `s` para receber um SMS."),
    "t_finishing": ("Waiting for the signed files…", "À espera dos ficheiros assinados…"),
    "phone_copied": ("Your phone number is on the clipboard.", "O teu número está copiado: é só colar."),
    "leftovers": ("Files left in {path}", "Ficheiros por arrumar em {path}"),
    "cancelled": ("Cancelled.", "Cancelado."),
    # defects
    "not_signed": ("not signed", "não foi assinado"),
    "not_original": ("the content does not match the original", "o conteúdo não corresponde ao original"),
    "no_new_signature": ("no new signature", "não tem assinatura nova"),
    "invalid": ("the signature is not valid", "a assinatura não é válida"),
    "no_timestamp": ("signed, but without a timestamp", "assinado, mas sem selo temporal"),
    "target_appeared": ("{target} appeared meanwhile; the signed copy is in {signed}",
                        "{target} apareceu entretanto; o assinado ficou em {signed}"),
    # verify
    "v_none": ("no signatures", "sem assinaturas"),
    "v_valid": ("valid", "válida"),
    "v_invalid": ("NOT VALID", "NÃO VÁLIDA"),
    "v_partial": ("the file was changed or signed again afterwards",
                  "o ficheiro foi alterado ou assinado de novo depois"),
    "v_timestamped": ("timestamped", "com selo temporal"),
    "v_note": ("This checks integrity, not who issued the certificate. For that, use "
               "https://validador.autenticacao.gov.pt/validation",
               "Isto verifica a integridade, não quem emitiu o certificado. Para isso, usa "
               "https://validador.autenticacao.gov.pt/validation"),
    # doctor and config
    "d_app": ("Autenticação.gov app", "App Autenticação.gov"),
    "d_pdfsig": ("pdfsig (poppler)", "pdfsig (poppler)"),
    "d_closed": ("App is closed", "App está fechada"),
    "d_access": ("Terminal may operate the app (Accessibility)", "O terminal pode comandar a app (Acessibilidade)"),
    "d_phone": ("Phone number saved (optional)", "Número de telemóvel guardado (opcional)"),
    "missing": ("missing", "falta"),
    "yes": ("yes", "sim"),
    "no": ("no", "não"),
    "ask_phone": ("Phone number for Chave Móvel Digital: ", "Telemóvel da Chave Móvel Digital: "),
    "saved": ("Saved in {path}", "Guardado em {path}"),
    "c_phone": ("phone", "telemóvel"),
    "c_pin": ("saved, behind Touch ID", "guardado, atrás do Touch ID"),
    "c_lang": ("language", "língua"),
    "c_auto": ("automatic", "automática"),
    # errors
    "error": ("Error", "Erro"),
    "not_pdf": ("Not a PDF or a folder: {path}", "Não é um PDF nem uma pasta: {path}"),
    "nothing": ("No PDFs found.", "Não há PDFs."),
    "same_name": ("Two files would be saved as {name}. Sign them separately.",
                  "Dois ficheiros ficariam com o nome {name}. Assina-os em separado."),
    "exists": ("{path} already exists and is not this document signed. Move it or choose another --output.",
               "{path} já existe e não é este documento assinado. Muda-o de sítio ou escolhe outro --destino."),
    "too_many": ("The app takes up to {limit} files at a time; there are {count}.",
                 "A app aceita {limit} ficheiros de cada vez; são {count}."),
    "encrypted": ("{name} is encrypted, and the app cannot sign encrypted PDFs.",
                  "{name} está encriptado e a app não assina PDFs encriptados."),
    "no_pdfsig": ("pdfsig is missing. Install poppler: brew install poppler",
                  "Falta o pdfsig. Instala o poppler: brew install poppler"),
    "no_app": ("The Autenticação.gov app is missing. Get it at https://www.autenticacao.gov.pt/cc-aplicacao",
               "Falta a app Autenticação.gov. Descarrega-a em https://www.autenticacao.gov.pt/cc-aplicacao"),
    "app_open": ("Autenticação.gov is already open. Close it and try again.",
                 "A Autenticação.gov já está aberta. Fecha-a e repete."),
    "no_access": ("To sign in the terminal, allow it under System Settings › Privacy & Security › Accessibility and "
                  "try again. Or use --window.",
                  "Para assinar no terminal, autoriza-o em Definições do Sistema › Privacidade e Segurança › "
                  "Acessibilidade e repete. Ou usa --janela."),
    "bad_pin": ("The PIN has 4 to 8 digits. Nothing was sent.", "O PIN tem 4 a 8 dígitos. Nada foi enviado."),
    "app_says": ("Autenticação.gov says: {message}", "A Autenticação.gov diz: {message}"),
    "app_silent": ("Autenticação.gov stopped without signing. Try again with --window.",
                   "A Autenticação.gov parou sem assinar. Repete com --janela."),
    "app_closed": ("Autenticação.gov closed before signing.", "A Autenticação.gov fechou antes de assinar."),
    "app_changed": ("Autenticação.gov did not respond as expected. Try again with --window.",
                    "A Autenticação.gov não respondeu como esperado. Repete com --janela."),
    "pins_differ": ("The two PINs are different. Nothing was saved.",
                    "Os dois PINs são diferentes. Nada foi guardado."),
    "no_enclave": ("This Mac has no Touch ID ready to use, so the PIN was not saved.",
                   "Este Mac não tem o Touch ID pronto a usar, por isso o PIN não foi guardado."),
    "bad_phone": ("Not a Portuguese mobile number: it should have 9 digits and start with 9.",
                  "Número inválido: tem de ser um telemóvel português, com 9 dígitos a começar por 9."),
}

_lang = "en"


def _macos_language():
    if sys.platform != "darwin":
        return ""
    r = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True)
    found = re.search(r'"?([A-Za-z]{2})[-_"\n,]', r.stdout)
    return found[1] if found else ""


def detect(explicit=None):
    """--lang, then ASSINAR_LANG, saved setting, shell locale, macOS language, and English last."""
    shell = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    if shell.split(".")[0] in ("C", "POSIX"):
        shell = ""
    for choice in (explicit, os.environ.get("ASSINAR_LANG"), config.load().get("lang")):
        if choice and choice[:2].lower() in LANGS:
            return choice[:2].lower()
    system = (shell or _macos_language())[:2].lower()
    return system if system in LANGS else "en"


def use(lang):
    global _lang
    _lang = lang


def t(key, **values):
    return MESSAGES[key][LANGS.index(_lang)].format(**values)
