"""Streamlit finto per provare le pagine senza installare Streamlit (solo per i test)."""
import sys
import types
from contextlib import contextmanager

import matplotlib.pyplot as plt


class Stop(Exception):
    pass


CALLS = {"pyplot": 0, "dataframe": 0, "metric": 0, "errors": []}
OVERRIDES = {}      # etichetta -> valore (o indice per selectbox/radio)
SS = {}


class _Ctx:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __getattr__(self, name):
        return getattr(ST, name)


def _opts(o):
    return list(o) if not isinstance(o, dict) else list(o)


def _resolve(label, key, default):
    if key is not None:
        if key not in SS:
            SS[key] = OVERRIDES.get(label, default)
        return SS[key]
    return OVERRIDES.get(label, default)


def selectbox(label, options, index=0, key=None, on_change=None, format_func=None, **k):
    o = _opts(options)
    if key is not None and key in SS and SS[key] in o:
        return SS[key]
    v = OVERRIDES.get(label, o[index] if o and index is not None else None)
    if isinstance(v, int) and not isinstance(o[0] if o else None, int) and label in OVERRIDES:
        v = o[v]
    if key is not None:
        SS[key] = v
    return v


def radio(label, options, index=0, key=None, horizontal=False, format_func=None, **k):
    o = _opts(options)
    if key is not None and key in SS and SS[key] in o:
        return SS[key]
    v = OVERRIDES.get(label, o[index])
    if key is not None:
        SS[key] = v
    return v


def multiselect(label, options, default=None, key=None, format_func=None, **k):
    if key is not None and key in SS:
        return SS[key]
    v = OVERRIDES.get(label, default or [])
    if key is not None:
        SS[key] = v
    return v


def slider(label, mn=0, mx=100, value=None, step=None, key=None, **k):
    if key is not None and key in SS:
        return SS[key]
    v = OVERRIDES.get(label, value if value is not None else mn)
    if key is not None:
        SS[key] = v
    return v


def select_slider(label, options=None, value=None, **k):
    return OVERRIDES.get(label, value if value is not None else options[0])


def checkbox(label, value=False, key=None, **k):
    return OVERRIDES.get(label, value)


def number_input(label, value=0.0, **k):
    return OVERRIDES.get(label, value)


def text_input(label, value="", key=None, **k):
    if key is not None and key in SS:
        return SS[key]
    if key is not None:
        SS[key] = value
    return value


def file_uploader(*a, **k):
    return None


def button(label, **k):
    return OVERRIDES.get(label, False)


def columns(spec, **k):
    n = spec if isinstance(spec, int) else len(spec)
    return [_Ctx() for _ in range(n)]


def tabs(labels):
    return [_Ctx() for _ in labels]


def expander(*a, **k):
    return _Ctx()


def container(*a, **k):
    return _Ctx()


def pyplot(fig=None, **k):
    CALLS["pyplot"] += 1
    if fig is not None:
        fig.canvas.draw()
        plt.close(fig)


def dataframe(df, **k):
    CALLS["dataframe"] += 1
    assert hasattr(df, "shape")


def metric(*a, **k):
    CALLS["metric"] += 1


def stop():
    raise Stop()


def rerun():
    raise Stop()


def cache_data(*a, **k):
    if len(a) == 1 and callable(a[0]):
        return a[0]
    return lambda f: f


def _noop(*a, **k):
    return None


class _ColumnConfig:
    def __getattr__(self, name):
        return lambda *a, **k: (name, a, k)


ST = types.ModuleType("streamlit")
for _n, _f in dict(selectbox=selectbox, radio=radio, multiselect=multiselect, slider=slider, select_slider=select_slider,
                   checkbox=checkbox, number_input=number_input, text_input=text_input, file_uploader=file_uploader,
                   button=button, columns=columns, tabs=tabs, expander=expander, container=container, pyplot=pyplot,
                   dataframe=dataframe, metric=metric, stop=stop, rerun=rerun, cache_data=cache_data).items():
    setattr(ST, _n, _f)
for _n in ("title", "header", "subheader", "caption", "markdown", "write", "code", "warning", "info", "success", "error",
           "download_button", "set_page_config", "divider", "text"):
    setattr(ST, _n, _noop)
ST.session_state = SS
ST.column_config = _ColumnConfig()
ST.sidebar = _Ctx()


def install():
    sys.modules["streamlit"] = ST
    return ST
