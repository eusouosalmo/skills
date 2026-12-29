# mobile

Skills para publicar apps de celular. Instruções em inglês; o relatório sai na sua língua.

- [store-check](store-check/SKILL.md) (beta): confere se um app está pronto para o Google Play e a App Store, com a prova de cada regra, e diz o que falta e quem resolve.

## Instalar

```bash
npx skills@latest add eusouosalmo/skills --skill store-check
```

Depois, dentro da pasta do seu app, peça: "quero subir meu app na Play Store, o que falta?". Se já tiver o arquivo do build (`.aab`, `.apk` ou `.ipa`), diga onde ele está.

## O que a store-check faz e o que não faz

Serve para app nativo, React Native, Expo, Flutter ou jogo. Lê o build, o código e as páginas oficiais, compara o que o app promete com o que ele entrega, confere os termos do que veio de fora (bibliotecas, fontes, sons, imagens e vozes de IA) e deixa prontos os textos e as respostas para você colar.

- **Não garante aprovação.** Quem decide é a loja, e ela pode ver algo que a skill não viu.
- **Não é parecer jurídico.** Das leis, cobre só o Brasil, e aponta o que está em aberto.
- **As regras mudam.** A lista tem a data em que cada página foi lida, e a skill manda reler o que está velho ou bloqueia.
- **Vale para o build conferido.** Mudou biblioteca, função ou preço, confira de novo.
- **Não envia nada,** não abre os consoles, não aceita termos e não responde formulários por você.
- **O script** lê `.aab`, `.apk` e `.ipa` e precisa só de Python 3.8. Sem Python ou sem build, ela segue pelo código e marca como "não se sabe" o que só o build prova.
