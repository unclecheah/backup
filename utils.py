from config import config
from datetime import datetime
import math

class StatusLine:
    spn = "|\\-/"

    def __init__ (self):
        self.spnCnt = 0
        self.strLength = 0

    def clr (self):
        print ("\r" + ' ' * (self.strLength + 2) + "\r", end = '', flush = True)

    def prn (self, s):
        self.clr ()
        print ("\r" + self.spn[self.spnCnt] + " " + s, end = '', flush = True)
        self.strLength = len(s)
        self.spnCnt += 1
        if self.spnCnt == len(self.spn): self.spnCnt = 0


def epoch2s (epoch):        #   epoch to string
    return datetime.fromtimestamp (epoch).strftime (config['timetmpl'])

def s2epoch (s):            #   string to epoch
    return math.trunc (datetime.strptime (s, config['timetmpl']).timestamp())

def currTime ():            #   current time in YYYYMMDDhhmmss
    return datetime.now().strftime(config['timetmpl'])
