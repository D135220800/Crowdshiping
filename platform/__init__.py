import importlib.util
import os
import sys
import sysconfig

# Charger le module standard library 'platform' même si un package local nommé
# 'platform' existe dans l'arborescence du projet.
try:
    stdlib_dir = sysconfig.get_paths()["stdlib"]
    stdlib_platform_path = os.path.join(stdlib_dir, "platform.py")
    spec = importlib.util.spec_from_file_location("stdlib_platform", stdlib_platform_path)
    _stdlib_platform = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(_stdlib_platform)
    for name in dir(_stdlib_platform):
        if not name.startswith("__"):
            globals()[name] = getattr(_stdlib_platform, name)
except Exception:
    pass
