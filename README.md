# 📑 Contratos Menores Galiza

Aplicación analítica e buscador de contratos menores do sector público en Galicia desenvolvida sobre Streamlit e SQLite.


## Uso

```bash
alex@vosjod:/tmp $ git clone git@github.com:alexandregz/contratos_menores_Galiza.git
Cloning into 'contratos_menores_Galiza'...
remote: Enumerating objects: 315, done.
remote: Counting objects: 100% (315/315), done.
remote: Compressing objects: 100% (222/222), done.
remote: Total 315 (delta 204), reused 202 (delta 91), pack-reused 0 (from 0)
Receiving objects: 100% (315/315), 1.17 MiB | 2.46 MiB/s, done.
Resolving deltas: 100% (204/204), done.
alex@vosjod:/tmp $
(.env) alex@vosjod:/tmp/contratos_menores_Galiza (main)$ pip install -r requirements.txt
(.env) alex@vosjod:/tmp/contratos_menores_Galiza (main)$ pip install -r requirements.txt
Collecting streamlit>=1.30.0
  Downloading streamlit-1.50.0-py3-none-any.whl (10.1 MB)
     |████████████████████████████████| 10.1 MB 2.2 MB/s
Collecting pandas>=2.0.0
  Downloading pandas-2.3.3-cp39-cp39-macosx_11_0_arm64.whl (10.8 MB)
  
Collecting charset_normalizer<4,>=2
  Downloading charset_normalizer-3.4.9-cp39-cp39-macosx_10_9_universal2.whl (306 kB)
     |████████████████████████████████| 306 kB 19.0 MB/s
Collecting urllib3<3,>=1.21.1
  Downloading urllib3-2.6.3-py3-none-any.whl (131 kB)
     |████████████████████████████████| 131 kB 11.0 MB/s
Installing collected packages: typing-extensions, rpds-py, attrs, referencing, pycparser, smmap, six, pyasn1, MarkupSafe, jsonschema-specifications, idna, h11, exceptiongroup, cffi, certifi, urllib3, tzdata, typing-inspection, pytz, python-dateutil, pydantic-core, pyasn1-modules, packaging, numpy, narwhals, jsonschema, jinja2, httpcore, gitdb, cryptography, charset-normalizer, anyio, annotated-types, websockets, tornado, toml, tenacity, requests, pydeck, pydantic, pyarrow, protobuf, pillow, pandas, httpx, google-auth, gitpython, click, cachetools, blinker, altair, streamlit, python-dotenv, google-genai
Successfully installed MarkupSafe-3.0.3 altair-5.5.0 annotated-types-0.7.0 anyio-4.12.1 attrs-26.1.0 blinker-1.9.0 cachetools-6.2.6 certifi-2026.7.22 cffi-2.0.0 charset-normalizer-3.4.9 click-8.1.8 cryptography-50.0.0 exceptiongroup-1.3.1 gitdb-4.0.12 gitpython-3.1.58 google-auth-2.50.0 google-genai-1.47.0 h11-0.16.0 httpcore-1.0.9 httpx-0.28.1 idna-3.18 jinja2-3.1.6 jsonschema-4.25.1 jsonschema-specifications-2025.9.1 narwhals-2.21.0 numpy-2.0.2 packaging-25.0 pandas-2.3.3 pillow-11.3.0 protobuf-6.33.6 pyarrow-21.0.0 pyasn1-0.6.4 pyasn1-modules-0.4.2 pycparser-2.23 pydantic-2.13.4 pydantic-core-2.46.4 pydeck-0.9.3 python-dateutil-2.9.0.post0 python-dotenv-1.2.1 pytz-2026.3.post1 referencing-0.36.2 requests-2.32.5 rpds-py-0.27.1 six-1.17.0 smmap-5.0.3 streamlit-1.50.0 tenacity-9.1.2 toml-0.10.2 tornado-6.5.8 typing-extensions-4.16.0 typing-inspection-0.4.2 tzdata-2026.3 urllib3-2.6.3 websockets-15.0.1
(.env) alex@vosjod:/tmp/contratos_menores_Galiza (main)$
(.env) alex@vosjod:/tmp/contratos_menores_Galiza (main)$ streamlit run app_streamlit.py
/private/tmp/contratos_menores_Galiza/.env/lib/python3.9/site-packages/urllib3/__init__.py:35: NotOpenSSLWarning: urllib3 v2 only supports OpenSSL 1.1.1+, currently the 'ssl' module is compiled with 'LibreSSL 2.8.3'. See: https://github.com/urllib3/urllib3/issues/3020
  warnings.warn(

  You can now view your Streamlit app in your browser.

  Local URL: http://localhost:8501
  Network URL: http://192.168.1.151:8501
  External URL: http://188.65.93.128:8501

  For better performance, install the Watchdog module:

  $ xcode-select --install
  $ pip install watchdog

ERROR:root:❌ [xestor_db] ERRO CRÍTICO: Non se atopa a base de datos en '/private/tmp/contratos_menores_Galiza/contratos_menores.sqlite'
2026-08-10 01:24:16.904 Uncaught app execution
Traceback (most recent call last):
  File "/private/tmp/contratos_menores_Galiza/.env/lib/python3.9/site-packages/streamlit/runtime/scriptrunner/exec_code.py", line 128, in exec_func_with_error_handling
    result = func()
  File "/private/tmp/contratos_menores_Galiza/.env/lib/python3.9/site-packages/streamlit/runtime/scriptrunner/script_runner.py", line 669, in code_to_exec
    exec(code, module.__dict__)  # noqa: S102
  File "/private/tmp/contratos_menores_Galiza/app_streamlit.py", line 138, in <module>
    resumo_db = xestor_db.obter_resumo_base_datos()
  File "/private/tmp/contratos_menores_Galiza/.env/lib/python3.9/site-packages/streamlit/runtime/caching/cache_utils.py", line 227, in __call__
    return self._get_or_create_cached_value(args, kwargs, spinner_message)
  File "/private/tmp/contratos_menores_Galiza/.env/lib/python3.9/site-packages/streamlit/runtime/caching/cache_utils.py", line 269, in _get_or_create_cached_value
    return self._handle_cache_miss(cache, value_key, func_args, func_kwargs)
  File "/private/tmp/contratos_menores_Galiza/.env/lib/python3.9/site-packages/streamlit/runtime/caching/cache_utils.py", line 328, in _handle_cache_miss
    computed_value = self._info.func(*func_args, **func_kwargs)
  File "/private/tmp/contratos_menores_Galiza/xestor_db.py", line 1610, in obter_resumo_base_datos
    with obter_conexion() as conn:
  File "/private/tmp/contratos_menores_Galiza/xestor_db.py", line 40, in obter_conexion
    raise FileNotFoundError(f"❌ A base de datos non existe na ruta: '{DB_PATH}'.")
FileNotFoundError: ❌ A base de datos non existe na ruta: '/private/tmp/contratos_menores_Galiza/contratos_menores.sqlite'.
^C  Stopping...
(.env) alex@vosjod:/tmp/contratos_menores_Galiza (main)$
```


## Screenshots

![test](screenshots/screenshot_01.png)

![test](screenshots/screenshot_02.png)

![test](screenshots/screenshot_03.png)

![test](screenshots/screenshot_04.png)

![test](screenshots/screenshot_05.png)

![test](screenshots/screenshot_06.png)

![test](screenshots/screenshot_07.png)

![test](screenshots/screenshot_08.png)

![test](screenshots/screenshot_09.png)