# 🌊 Deep-Sea Enablers — Investment Research & Private Markets Dashboard

Application interactive Python / Streamlit dédiée à l'analyse d'investissement sur la thématique des **grands fonds marins** (robotique autonome AUV/ROV, cartographie Seabed 2030, défense sous-marine et infrastructures câblées), avec un filtre ESG d'exclusion par défaut du *Deep-Sea Mining*.

🔗 **Accès à l'application en direct :** https://deep-sea-enablers-raphael-armitano.streamlit.app/

## Fonctionnalités clés
- **Synthèse exécutive & Veille live :** Chiffres clés (Seabed 2030, TeleGeography), architecture des 3 piliers, contre-thèse (*Bear Case*) et flux d'actualités sectorielles en direct.
- **Carte stratégique interactive :** Superposition des câbles sous-marins mondiaux, des ZEE (Europe + Outre-mer, États-Unis, Chine), des 4 zones critiques européennes et de 22 PME/ETI européennes.
- **Backtester 100 % EUR & Audit institutionnel :** Indice thématique (17 *Enablers* + 3 acteurs *Mining* testables) converti quotidiennement en EUR, pondérations (`1/N`, `Cap-Weighted`, `Risk Parity`), rebalancement trimestriel, frais simulés (TER), Alpha/Bêta/Capture, courbe de Drawdown, stress-tests de crises, carte Risque/Rendement, simulateur *Core + Satellite*, attribution exacte (Carino) et export **Factsheet** imprimable en PDF.
- **Structuration Private Markets :** Screener européen et simulateur comparant **Private Equity**, **OCA privées (Mezzanine)** et **Dette Privée / Infra** avec calcul de TRI exact sur flux annuels, courbes de convexité et heatmaps de sensibilité.

## Stack technique
`Python` · `Streamlit` · `Pandas` · `NumPy` · `Plotly` · `yfinance` · `Requests`

## Lancer en local
```bash
pip install -r requirements.txt
streamlit run app.py
