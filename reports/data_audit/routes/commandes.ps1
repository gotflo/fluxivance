# Exécuter à la racine d’une copie du projet pour conserver les captures originales.
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
New-Item -ItemType Directory -Force data/audit/routes | Out-Null

python -X utf8 reports/data_audit/routes/capture.py saaq_catalog.json 'https://www.donneesquebec.ca/recherche/api/3/action/package_show?id=rapports-d-accident'
python -X utf8 reports/data_audit/routes/capture.py mtmd_catalog.json 'https://www.donneesquebec.ca/recherche/api/3/action/package_show?id=travaux-routiers'
python -X utf8 reports/data_audit/routes/capture.py saguenay_road_catalog.json 'https://www.donneesquebec.ca/recherche/api/3/action/package_show?id=sag_entrave_a_la_circulation'
foreach ($s in 'mtmd','saguenay_road','saaq') {
    $resources = (Get-Content "data/audit/routes/${s}_catalog.json" -Raw -Encoding utf8 | ConvertFrom-Json).result.resources
    foreach ($res in $resources) {
        if ($res.format -eq 'GeoJSON') {
            python -X utf8 reports/data_audit/routes/capture.py "${s}.geojson" $res.url
        }
        if ($res.format -eq 'PDF') {
            python -X utf8 reports/data_audit/routes/capture.py "${s}_dictionary.pdf" $res.url
        }
    }
}
python -X utf8 reports/data_audit/routes/capture.py licence.html 'https://www.donneesquebec.ca/licence/'
python -X utf8 reports/data_audit/routes/capture.py ccby.html 'https://creativecommons.org/licenses/by/4.0/deed.fr'
pdftotext -layout -enc UTF-8 data/audit/routes/saaq_dictionary.pdf data/audit/routes/saaq_dictionary.txt
pdftotext -layout -enc UTF-8 data/audit/routes/saguenay_road_dictionary.pdf data/audit/routes/saguenay_road_dictionary.txt

# La commande annual.py a d’abord échoué sur l’en-tête original.
# Le contrôle ponctuel suivant a permis d’isoler les tabulations avant REG_ADM.
python -X utf8 -c "import urllib.request as u;url='https://dq-prd-bucket1.s3.ca-central-1.amazonaws.com/saaq/Rapport_Accident_2022.csv';r=u.urlopen(u.Request(url,headers={'Range':'bytes=0-400'}), timeout=15); print(r.status,repr(r.readline(401)))"
python -X utf8 reports/data_audit/routes/annual.py
python -X utf8 reports/data_audit/routes/geo_quality.py
python -X utf8 reports/data_audit/routes/index_results.py
