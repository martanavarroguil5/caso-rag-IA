# Diagnóstico del sistema · 2026-12-08 18:35

- Python 3.12.13 · Windows 11 · AMD64
- Paquetes: chromadb 1.5.9, sentence-transformers 6.3.0, torch 2.15.0, rank-bm25 0.2.2, pypdf 7.3.1, openpyxl 3.1.5, streamlit 1.68.0, youtube-transcript-api 1.2.6, yt-dlp 2026.12.06, requests 2.34.2, pandas 3.1.2, numpy 2.5.5
- GPU (CUDA): no
- LLM configurado: ollama:qwen2.5:7b

## Pasos

| Paso | Resultado | Segundos |
|---|---|---|
| ingest_pdfs | OK | 41 |
| download_series | OK | 20 |
| load_series | OK | 75 |

## Corpus documental

- Archivos registrados: 324
  - wikipedia_en: 274 archivos, 9.8 MB
  - web_federalreservehistory: 21 archivos, 0.2 MB
  - wikipedia_es: 21 archivos, 0.6 MB
  - pdf: 8 archivos, 19.4 MB
- Wikipedia: 295 artículos descargados de 310 listados
- Chroma: no disponible (NotFoundError)

## Series estadísticas

| Serie | Observaciones | Ámbitos | Periodo |
|---|---|---|---|
| bm_pib_real_crec | 14388 | 262 | 1961–2025 |
| bm_pib_real | 14561 | 261 | 1960–2025 |
| bm_pib_nominal | 14811 | 262 | 1960–2025 |
| bm_pib_pc_real | 14561 | 261 | 1960–2025 |
| bm_inflacion | 11547 | 241 | 1960–2025 |
| bm_desempleo | 8211 | 235 | 1991–2025 |
| bm_deuda | 1799 | 120 | 1970–2024 |
| bm_comercio | 11218 | 239 | 1960–2025 |
| bm_exportaciones | 11427 | 239 | 1960–2025 |
| bm_cuenta_corriente | 7773 | 200 | 1960–2025 |
| fmi_pib_real_crec | 10921 | 229 | 1980–2031 |
| fmi_inflacion | 10809 | 228 | 1980–2031 |
| fmi_desempleo | 5161 | 122 | 1980–2031 |
| fmi_deuda | 8098 | 226 | 1980–2031 |
| fmi_saldo_fiscal | 8813 | 229 | 1980–2031 |
| fmi_cuenta_corriente | 10555 | 228 | 1980–2031 |
| es_desempleo | 265 | 15 | 2003–2025 |
| es_pib_real_crec | 522 | 16 | 1975–2025 |
| es_pib_real | 537 | 16 | 1975–2025 |
| es_pib_pc_real | 537 | 16 | 1975–2025 |
| es_inflacion | 468 | 16 | 1996–2025 |
| es_deuda | 486 | 16 | 1995–2025 |
| es_pib_trim_interanual | 2064 | 16 | 1981-Q1–2026-Q3 |
| es_pib_trim_intertrimestral | 2112 | 16 | 1980-Q2–2026-Q3 |
| fred_pib_real_crec_eeuu | 96 | 1 | 1930–2025 |
| fred_desempleo_eeuu | 946 | 1 | 1948-01–2026-11 |
| fred_ipc_eeuu | 1365 | 1 | 1913-01–2026-10 |
| fred_tipo_fed | 869 | 1 | 1954-07–2026-11 |
| md_pib_pc | ⚠ 0 |  |  |
- Ámbito ESP: 1295 observaciones
- Ámbito EA20: 397 observaciones
- Ámbito EMU: 476 observaciones
- Ámbito WLD: 455 observaciones
- Ámbito USA: 4111 observaciones
- Ámbito ECS: 444 observaciones
- Ámbito EAS: 469 observaciones

## Fechas clave

pendiente: 78

## Avisos y errores del log

```

▶ ingest_pdfs  (18:33:40)
18:34:20 WARNING fontTools is required to fully parse the encoding of a CFF Type1 font in font dictionary {'/Type': '/Font', '/Encoding': IndirectObject(245, 0, 2943223923392), '/BaseFont': '/BOFGDN+GillSansMyriad-CondensedBold', '/FirstChar': 32, '/LastChar': 133, '/Subtype': '/Type1', '/ToUnicode': IndirectObject(259, 0, 2943223923392), '/FontDescriptor': IndirectObject(249, 0, 2943223923392), '/Widths': [333, 333, 333, 333, 333, 333, 333, 333, 354, 354, 333, 333, 271, 344, 271, 281, 521, 521, 521, 521, 521, 521, 521, 521, 521, 521, 271, 333, 333, 333, 333, 354, 333, 531, 563, 521, 604, 510, 448, 594, 615, 292, 292, 583, 479, 729, 615, 615, 542, 333, 552, 448, 500, 594, 542, 852, 604, 542, 333, 333, 333, 333, 333, 333, 333, 479, 542, 427, 542, 469, 292, 479, 531, 260, 260, 521, 260, 813, 531, 521, 542, 333, 396, 396, 396, 531, 479, 708, 479, 479, 333, 333, 333, 333, 333, 333, 333, 333, 333, 333, 333, 500]}, but is not installed. Consider installing fontTools if you encounter encoding problems.
18:34:20 WARNING fontTools is required to fully parse the encoding of a CFF Type1 font in font dictionary {'/Type': '/Font', '/Encoding': IndirectObject(250, 0, 2943223923392), '/BaseFont': '/BOFGDO+GillSansMyriad-Condensed', '/FirstChar': 32, '/LastChar': 121, '/Subtype': '/Type1', '/ToUnicode': IndirectObject(257, 0, 2943223923392), '/FontDescriptor': IndirectObject(251, 0, 2943223923392), '/Widths': [333, 333, 333, 333, 333, 333, 333, 333, 229, 229, 333, 333, 333, 333, 177, 281, 365, 365, 365, 365, 365, 365, 365, 365, 365, 365, 177, 333, 333, 667, 333, 333, 333, 354, 385, 333, 333, 364, 333, 333, 333, 333, 333, 333, 333, 333, 417, 427, 375, 333, 365, 281, 313, 333, 333, 333, 333, 333, 333, 333, 333, 333, 333, 500, 333, 333, 354, 281, 354, 313, 188, 333, 354, 177, 333, 344, 167, 531, 354, 344, 354, 333, 250, 250, 229, 354, 302, 448, 323, 313]}, but is not installed. Consider installing fontTools if you encounter encoding problems.
18:34:20 WARNING fontTools is required to fully parse the encoding of a CFF Type1 font in font dictionary {'/Type': '/Font', '/Encoding': IndirectObject(250, 0, 2943223923392), '/BaseFont': '/BOFGDO+GillSansMyriad-Condensed', '/FirstChar': 32, '/LastChar': 121, '/Subtype': '/Type1', '/ToUnicode': IndirectObject(257, 0, 2943223923392), '/FontDescriptor': IndirectObject(251, 0, 2943223923392), '/Widths': [333, 333, 333, 333, 333, 333, 333, 333, 229, 229, 333, 333, 333, 333, 177, 281, 365, 365, 365, 365, 365, 365, 365, 365, 365, 365, 177, 333, 333, 667, 333, 333, 333, 354, 385, 333, 333, 364, 333, 333, 333, 333, 333, 333, 333, 333, 417, 427, 375, 333, 365, 281, 313, 333, 333, 333, 333, 333, 333, 333, 333, 333, 333, 500, 333, 333, 354, 281, 354, 313, 188, 333, 354, 177, 333, 344, 167, 531, 354, 344, 354, 333, 250, 250, 229, 354, 302, 448, 323, 313]}, but is not installed. Consider installing fontTools if you encounter encoding problems.
18:34:20 WARNING fontTools is required to fully parse the encoding of a CFF Type1 font in font dictionary {'/Type': '/Font', '/Encoding': IndirectObject(245, 0, 2943223923392), '/BaseFont': '/BOFGDN+GillSansMyriad-CondensedBold', '/FirstChar': 32, '/LastChar': 133, '/Subtype': '/Type1', '/ToUnicode': IndirectObject(259, 0, 2943223923392), '/FontDescriptor': IndirectObject(249, 0, 2943223923392), '/Widths': [333, 333, 333, 333, 333, 333, 333, 333, 354, 354, 333, 333, 271, 344, 271, 281, 521, 521, 521, 521, 521, 521, 521, 521, 521, 521, 271, 333, 333, 333, 333, 354, 333, 531, 563, 521, 604, 510, 448, 594, 615, 292, 292, 583, 479, 729, 615, 615, 542, 333, 552, 448, 500, 594, 542, 852, 604, 542, 333, 333, 333, 333, 333, 333, 333, 479, 542, 427, 542, 469, 292, 479, 531, 260, 260, 521, 260, 813, 531, 521, 542, 333, 396, 396, 396, 531, 479, 708, 479, 479, 333, 333, 333, 333, 333, 333, 333, 333, 333, 333, 333, 500]}, but is not installed. Consider installing fontTools if you encounter encoding problems.
18:34:20 WARNING fontTools is required to fully parse the encoding of a CFF Type1 font in font dictionary {'/Type': '/Font', '/Encoding': IndirectObject(250, 0, 2943223923392), '/BaseFont': '/BOFGDO+GillSansMyriad-Condensed', '/FirstChar': 32, '/LastChar': 121, '/Subtype': '/Type1', '/ToUnicode': IndirectObject(257, 0, 2943223923392), '/FontDescriptor': IndirectObject(251, 0, 2943223923392), '/Widths': [333, 333, 333, 333, 333, 333, 333, 333, 229, 229, 333, 333, 333, 333, 177, 281, 365, 365, 365, 365, 365, 365, 365, 365, 365, 365, 177, 333, 333, 667, 333, 333, 333, 354, 385, 333, 333, 364, 333, 333, 333, 333, 333, 333, 333, 333, 417, 427, 375, 333, 365, 281, 313, 333, 333, 333, 333, 333, 333, 333, 333, 333, 333, 500, 333, 333, 354, 281, 354, 313, 188, 333, 354, 177, 333, 344, 167, 531, 354, 344, 354, 333, 250, 250, 229, 354, 302, 448, 323, 313]}, but is not installed. Consider installing fontTools if you encounter encoding problems.
18:34:20 WARNING fontTools is required to fully parse the encoding of a CFF Type1 font in font dictionary {'/Type': '/Font', '/Encoding': IndirectObject(245, 0, 2943223923392), '/BaseFont': '/BOFGDN+GillSansMyriad-CondensedBold', '/FirstChar': 32, '/LastChar': 133, '/Subtype': '/Type1', '/ToUnicode': IndirectObject(259, 0, 2943223923392), '/FontDescriptor': IndirectObject(249, 0, 2943223923392), '/Widths': [333, 333, 333, 333, 333, 333, 333, 333, 354, 354, 333, 333, 271, 344, 271, 281, 521, 521, 521, 521, 521, 521, 521, 521, 521, 521, 271, 333, 333, 333, 333, 354, 333, 531, 563, 521, 604, 510, 448, 594, 615, 292, 292, 583, 479, 729, 615, 615, 542, 333, 552, 448, 500, 594, 542, 852, 604, 542, 333, 333, 333, 333, 333, 333, 333, 479, 542, 427, 542, 469, 292, 479, 531, 260, 260, 521, 260, 813, 531, 521, 542, 333, 396, 396, 396, 531, 479, 708, 479, 479, 333, 333, 333, 333, 333, 333, 333, 333, 333, 333, 333, 500]}, but is not installed. Consider installing fontTools if you encounter encoding problems.
18:34:21 WARNING fontTools is required to fully parse the encoding of a CFF Type1 font in font dictionary {'/BaseFont': '/AAAPKB+AvenirNextW1G-Bold', '/Encoding': IndirectObject(3887, 0, 2943188809104), '/FirstChar': 32, '/FontDescriptor': IndirectObject(3888, 0, 2943188809104), '/LastChar': 87, '/Subtype': '/Type1', '/ToUnicode': IndirectObject(3889, 0, 2943188809104), '/Type': '/Font', '/Widths': [250, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 646, 512, 646, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 696, 774, 607, 576, 512, 512, 318, 512, 711, 526, 955, 790, 851, 512, 512, 663, 512, 581, 738, 512, 1025]}, but is not installed. Consider installing fontTools if you encounter encoding problems.
18:34:21 WARNING fontTools is required to fully parse the encoding of a CFF Type1 font in font dictionary {'/BaseFont': '/AAAPKG+AvenirNextW1G-Regular', '/Encoding': IndirectObject(3883, 0, 2943188809104), '/FirstChar': 2, '/FontDescriptor': IndirectObject(3884, 0, 2943188809104), '/LastChar': 117, '/Subtype': '/Type1', '/ToUnicode': IndirectObject(3885, 0, 2943188809104), '/Type': '/Font', '/Widths': [821, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 250, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 700, 512, 720, 757, 512, 512, 512, 512, 512, 512, 512, 510, 512, 512, 850, 512, 512, 512, 512, 570, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 512, 534, 512, 500, 637, 572, 512, 632, 512, 250, 512, 512, 252, 512, 581, 611, 512, 512, 512, 444, 317, 581]}, but is not installed. Consider installing fontTools if you encounter encoding problems.
18:34:21 WARNING PDF con problemas (corrige la URL en sources/pdfs.yaml o descárgalo a mano):
  bis_ar1932_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1932_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1932_en.pdf)
  bis_ar1933_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1933_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1933_en.pdf)
  bis_ar1934_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1934_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1934_en.pdf)
  bis_ar1937_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1937_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1937_en.pdf)
  bis_ar1947_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1947_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1947_en.pdf)
  bis_ar1959_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1959_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1959_en.pdf)
  bis_ar1972_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1972_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1972_en.pdf)
  bis_ar1974_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1974_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1974_en.pdf)
  bis_ar1980_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1980_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1980_en.pdf)
  bis_ar1983_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1983_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1983_en.pdf)
  bis_ar1988_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1988_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1988_en.pdf)
  bis_ar1993_en.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/arpdf/archive/ar1993_en.pdf  (https://www.bis.org/publ/arpdf/archive/ar1993_en.pdf)
  bis_intro_1930_1945.pdf: 404 Client Error: Not Found for url: https://www.bis.org/publ/bisp02a.pdf  (https://www.bis.org/publ/bisp02a.pdf)
  imf_weo_2008_oct.pdf: 404 Client Error: Not Found for url: https://www.imf.org/~/media/Websites/IMF/imported-flagship-issues/external/pubs/ft/weo/2008/02/pdf/_textpdf.ashx  (https://www.imf.org/external/pubs/ft/weo/2008/02/pdf/text.pdf)
  imf_weo_2009_apr.pdf: 404 Client Error: Not Found for url: https://www.imf.org/~/media/Websites/IMF/imported-flagship-issues/external/pubs/ft/weo/2009/01/pdf/_textpdf.ashx  (https://www.imf.org/external/pubs/ft/weo/2009/01/pdf/text.pdf)
  un_wesp_2009.pdf: 404 Client Error: Not Found for url: https://www.un.org/en/development/desa/policy/wesp/wesp_archive/2009wesp.pdf  (https://www.un.org/en/development/desa/policy/wesp/wesp_archive/2009wesp.pdf)
  un_wesp_2010.pdf: 404 Client Error: Not Found for url: https://www.un.org/en/development/desa/policy/wesp/wesp_archive/2010wesp.pdf  (https://www.un.org/en/development/desa/policy/wesp/wesp_archive/2010wesp.pdf)
  un_wesp_2005_2009_review.pdf: 404 Client Error: Not Found for url: https://www.un.org/en/development/desa/policy/wesp/wesp_archive/2009_2005wesp_review.pdf  (https://www.un.org/en/development/desa/policy/wesp/wesp_archive/2009_2005wesp_review.pdf)
  wb_east_asian_miracle_1993.pdf: 404 Client Error: Not Found for url: https://documents1.worldbank.org/curated/pt/975081468244550798/pdf/multi-page.pdf  (https://documents1.worldbank.org/curated/pt/975081468244550798/pdf/multi-page.pdf)
  nber_page_1994_east_asian_miracle.pdf: 502 Server Error: Bad Gateway for url: https://www.nber.org/system/files/chapters/c11011/c11011.pdf  (https://www.nber.org/system/files/chapters/c11011/c11011.pdf)
  bde_informe_anual_2011_cap6.pdf: 400 Client Error: Bad Request for url: https://repositorio.bde.es/bitstream/123456789/7481/1/cap6.pdf  (https://repositorio.bde.es/bitstream/123456789/7481/1/cap6.pdf)
  bde_discurso_linde_2013.pdf: 400 Client Error: Bad Request for url: https://repositorio.bde.es/bitstream/123456789/22362/1/IIPP-2013-009.pdf  (https://repositorio.bde.es/bitstream/123456789/22362/1/IIPP-2013-009.pdf)
  cepal_evolucion_deuda_externa_1988.pdf: 403 Client Error: Forbidden for url: https://repositorio.cepal.org/bitstreams/d9bdfbc7-2ac6-42d0-b266-b3fb30604028/download  (https://repositorio.cepal.org/bitstreams/d9bdfbc7-2ac6-42d0-b266-b3fb30604028/download)
  cepal_proceso_ajuste_1981_1986.pdf: 403 Client Error: Forbidden for url: https://repositorio.cepal.org/bitstreams/8afb4109-b590-40d2-8b41-731ce6a2ec75/download  (https://repositorio.cepal.org/bitstreams/8afb4109-b590-40d2-8b41-731ce6a2ec75/download)
  cepal_problema_deuda.pdf: 403 Client Error: Forbidden for url: https://repositorio.cepal.org/bitstreams/3fd92d51-9900-4828-84a1-646897304f01/download  (https://repositorio.cepal.org/bitstreams/3fd92d51-9900-4828-84a1-646897304f01/download)

▶ download_series  (18:34:22)

▶ load_series  (18:34:42)
18:35:57 WARNING · md_pib_pc: 0 observaciones
```
