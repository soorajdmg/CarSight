
DEBUG_PRINT = True
B = "\033[34m"
C = "\033[0m"
U = "\033[1m"
Y = "\033[33m"
R = "\033[31m"
def fmt(f:str, m:str):
    if f == "": return ":"
    elif m =="": return f"{U}{'/'.join(f.split("."))}.py{C}"
    return f"{U}{'/'.join(f.split("."))}.py@{m}{C}"
    

def info(msg, filep="", meth=""):
    if DEBUG_PRINT: print(f"{B}INFO {fmt(filep, meth)} {B}{msg}{C}")

def warn(msg, filep="", meth=""):
    if DEBUG_PRINT: print(f"{Y}WARN {fmt(filep, meth)} {Y}{msg}{C}")

def exception(msg, filep="", meth=""):
    if DEBUG_PRINT: print(f"{R}EXCP {fmt(filep, meth)} {R}{msg}{C}")