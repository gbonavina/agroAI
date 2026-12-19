# AgroIA: frontend

Next.js 16 com Tailwind 4. A landing fica em `/` e a área logada em `/app`.

## Rodar

Com a API em `http://127.0.0.1:8000` (outro endereço: copie `.env.example` para `.env.local`):

```bash
npm install
npm run dev
```

## Como está organizado

- `src/app/api/auth`: entrar, criar conta e sair. Guarda os tokens em cookies httpOnly.
- `src/app/api/v1`: repassa as chamadas para a API com o token e renova a sessão. Por isso a API não precisa de CORS.
- `src/components/landing` e `src/components/app`: telas. Na raiz de `components` fica o que as duas usam.
- `src/lib/acervo.ts`: cópia de `data/fontes_embrapa.json` para a landing. Atualize ao mudar o acervo.

## Serviços externos usados pelo navegador

- Esri World Imagery: imagem de satélite do mapa.
- IBGE: lista de municípios e centro do mapa de uma fazenda sem talhões.

Os créditos das fotos estão no rodapé da landing.
