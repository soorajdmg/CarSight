
DEBUG_PRINT = True

fmt = lambda x: f"{'- ' if len(x) > 0 else ""}{'.'.join(x)}"

def info(msg, *args):
    if DEBUG_PRINT: print(f"\033[34mINFO {fmt(args)}: {msg}\033[0m")

def warn(msg, *args):
    if DEBUG_PRINT: print(f"\033[33mWARN {fmt(args)}: {msg}\033[0m")

def exception(msg, *args):
    if DEBUG_PRINT: print(f"\033[31mEXCP {fmt(args)}: {msg}\033[0m")