# KaupaKaupa í gervigreindaraðstoðarmanni

Leitaðu að vörum í íslenskum netverslunum, berðu saman verð, finndu gjafir og skoðaðu skráð verð yfir tíma. KaupaKaupa sýnir vörur og tengla á verslanir; þú gengur frá kaupunum hjá versluninni.

Tengingin við KaupaKaupa krefst hvorki reiknings né API-lykils. Aðgangur að eiginleikum aðstoðarmannsins getur þó ráðist af áskrift eða stillingum vinnusvæðis.

## ChatGPT

Opinber skráning KaupaKaupa-viðbótarinnar er í undirbúningi. Enn er enginn staðfestur opinber uppsetningartengill.

Ef reikningurinn þinn leyfir sérsniðnar MCP-tengingar skaltu opna **Plugins**, velja plúsinn og **Add custom MCP server**. Sláðu inn KaupaKaupa sem heiti og þessa slóð:

```text
https://mcp.kaupakaupa.is/mcp
```

Veldu tengingu án auðkenningar, lestu viðvörunina og ljúktu við uppsetninguna. Byrjaðu nýtt samtal og veldu tenginguna með `@`. Ef valkosturinn birtist ekki skaltu athuga heimildir og framboð fyrir reikninginn. Sjá [nánari uppsetningu og heimildir](clients.md#chatgpt).

Bein tenging veitir aðgang að verkfærunum. Hún setur ekki upp meðfylgjandi verslunarleiðbeiningar og flokkasafn.

## Codex

Full viðbót tengir verkfærin og setur upp sameiginlegar verslunarleiðbeiningar. Úr staðbundnu afriti verkefnisins eða afþjappaðri viðbót:

```sh
codex plugin marketplace add /algild/slod/ad/kaupakaupa-mcp
codex plugin add kaupakaupa@kaupakaupa-mcp
```

Skiptu dæmisslóðinni út fyrir raunverulega slóð. Uppsetning útgáfu 1.1.0 var staðfest í Codex CLI 0.179.0. Raunveruleg verslunarsamtöl voru prófuð með eldri pakka í Codex CLI 0.177.4. Skráning í opinberri viðbótaskrá og virkni í skjáborðsforriti eru ekki staðfest með þeim prófunum.

Ef þú vilt aðeins tengja verkfærin:

```sh
codex mcp add kaupakaupa --url https://mcp.kaupakaupa.is/mcp
```

Notaðu aðra leiðina í hverju samtali svo þjónustan sé ekki skráð tvisvar.

## Claude og önnur forrit

Claude Code getur sett upp leiðbeiningarnar og tenginguna saman með viðbótinni. Claude.ai og Claude Desktop nota sérsniðna tengingu. Sjá [leiðbeiningar fyrir hvert forrit](clients.md), þar á meðal Cursor, Hermes og LM Studio. Próf í Claude Code staðfesta ekki sjálfkrafa virkni annarra forrita.

## Prófaðu þetta

- „Finndu þrjár ólíkar gjafir fyrir kaffiáhugamann, hverja undir 15.000 kr.“
- „Berðu saman verð á iPhone 17 Pro 256GB. Ekki taka Pro Max með.“
- „Er þessi afsláttur á kaffivél raunverulega lægra verð en áður?“
- „Finndu vatnsheldan vetrarjakka undir 35.000 kr. og segðu hvað er staðfest um eiginleikana.“

Verð eru í íslenskum krónum. Lagerstaða, stærðir og sendingarkostnaður geta verið óstaðfest eða breyst frá síðustu skoðun. Flokkun getur verið röng og verslanir geta sleppt upplýsingum um útfærslu. Staðfestu vöruna og lokaverðið hjá versluninni áður en þú kaupir.

## Ef tengingin virkar ekki

Athugaðu hvort viðbótin eða tengingin sé virk í samtalinu. Ef verkfærin sjást ekki þarf það ekki að þýða að þjónustan sé biluð. Byrjaðu nýtt samtal eftir uppsetningu. Ef villa nefnir tímabundið hámark beiðna skaltu bíða þann tíma sem villan tilgreinir. Sjá [bilanaleit](clients.md) fyrir forritið þitt.
