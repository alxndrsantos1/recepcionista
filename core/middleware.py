"""
Cabeçalhos de segurança extras, enviados em toda resposta.

- Content-Security-Policy (CSP): diz ao navegador que o site só pode usar
  scripts, estilos, fontes e imagens vindos dele mesmo. Se alguém conseguir
  injetar um <script> malicioso numa página, o navegador se recusa a rodá-lo.
  Por isso o projeto não usa JavaScript escrito dentro do HTML (inline).
- Permissions-Policy: o site não pede câmera, microfone nem localização.

O /admin é do próprio Django e fica de fora da CSP para não quebrar nada.
"""

POLITICA_DE_CONTEUDO = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "object-src 'none'",
])


class CabecalhosDeSeguranca:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        resposta = self.get_response(request)
        if not request.path.startswith("/admin/"):
            resposta.setdefault("Content-Security-Policy", POLITICA_DE_CONTEUDO)
        resposta.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        return resposta
