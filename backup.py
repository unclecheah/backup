# Planning
# ppt
# recordings - BB, Heart, Misc, Psalms
# scores - BB, Heart, Misc, musescore, OCP, others, Psalms
#        - exclude temp, .mscbackup, combined
#
# dst - get timestamp
# if src == ftp -> ftpWalk
#   - print file
#   - if gWrite, ftp -> fs
# else (src == fs) -> fsWalk
#   - print file
#   - if gWrite
#     - if dst == fs, fs -> fs
#     - else fs -> ftp


from ftplib import FTP, error_perm
from pathlib import Path
from config import config
from utils import *
import io
import math
import os
import shutil
import sys

gFtp = config['null']
gWrite = False
gSrc = None
gDst = None
gTS = None


########################################  file  ###################################
def fsWrtLog (path, data):
    # write data to file
    f = open (path, "w")
    f.write (data)
    f.close ()


def fsRdLog (path):
    # read file content
    if os.path.isfile (path):
        f = open (path, "r")
        return f.readline ()
    else:
        return config['nullts']


def fsUpdLog ():
    # update timestamp log with current timestamp
    fsWrtLog (config[gDst] + '/' + config['log'], currTime())


def fsGetFileTS (file):
    # read file modified timestamp - YYYYMMDDhhmmss
    mt = math.trunc (os.path.getmtime (file))
    ct = math.trunc (os.path.getctime (file))
    tt = max (mt, ct)
    return tt
    # ts = datetime.fromtimestamp (tt).strftime (config['timetmpl'])
    # return ts


def fsUpdFileTS (file, timeStr):
    # update file timestamp - YYYYMMDDhhmmss
    ts = s2epoch (timeStr)
    os.utime (file, (ts, ts))
    print ("UPD " + timeStr + " " + file, flush=True)


def fsWalk (path, preamble, dt = None):
    #   path - full path to start the walk
    #   preamble - first part of path to be ignored during compare
    info = []       #   [[file, modtime], ...]
    sl = StatusLine ()

    for root, dirs, files in os.walk (path):
        dirs[:] = [d for d in set(dirs) - config['excludes']]
        rt = root.replace ("\\", "/")           #   current root

        for dir in dirs:                # dir -> do nothing
            lname = (rt + "/" + dir)
            fname = lname[len(preamble)+1:]
            sl.prn (fname)

        for file in files:
            if file in [".", "..", config['log']]: continue      # files to ignore
            lname = (rt + "/" + file)
            fname = lname[len(preamble)+1:]
            # mtime = epoch2s (math.trunc (os.path.getmtime (lname)))
            mtime = epoch2s (fsGetFileTS (lname))
            sl.prn (fname)
            if (dt is None) or (mtime > dt):
                sl.clr ()
                print (mtime[:8] + "-" + mtime[8:] + " " + fname)
                info.append ([fname, mtime])

                if gWrite:
                    if isFtp (config[gDst]): fs2Ftp (fname, mtime)
                    else: fs2Fs (fname, mtime)

    if gWrite:
        if isFtp (config[gDst]): ftpUpdLog ()               # upd timestamp log
        else: fsUpdLog ()

    sl.clr ()
    info.sort ()
    return info


#########################################  ftp  ####################################
def isFtp (resource):
    if resource[:6] == "ftp://": return True
    else: return False


def ftpGetHost (resource):
    s = resource[6:]
    host = s.split('/')[0]
    return host


def ftpStripPreamble (resource):
    # remove ftp://host.com/ from resource string
    s = resource[6:]
    idx = s.index('/')
    return s[idx+1:]


def ftpMkPath (path):
    # create all required dir in a path
    currD = gFtp.pwd ()
    dirs = path.split('/')

    for dir in dirs:
        if dir:
            try:
                gFtp.cwd (dir)
            except error_perm as e:
                if '550' in str(e):
                    gFtp.mkd (dir)
                    gFtp.cwd (dir)
                else:
                    raise e

    gFtp.cwd (currD)


def ftpConn ():
    try:
        conn = FTP (
            host = config['ftp']['site'],
            user = config['ftp']['user'],
            passwd = config['ftp']['pwd']
        )

        print ("Connected to ftp server...")
        return conn
    except:
        print ("FTP error")
        exit ()


def ftpWrtLog (path, data):
    # write data to file
    data = io.BytesIO (data.encode('ascii'))
    gFtp.storbinary ('STOR ' +  path, data)


def ftpRdLog (path):
    # read file content
    currD = gFtp.pwd ()
    file = os.path.basename (path)
    gFtp.cwd (os.path.dirname (path))

    if file in gFtp.nlst ():
        data = io.BytesIO ()
        gFtp.retrbinary ('RETR ' + file, data.write)
        return data.getvalue().decode('ascii')

    gFtp.cwd (currD)

    return config['nullts']


def ftpUpdLog ():
    # update timestamp log with current timestamp
    ftpWrtLog (config['log'], currTime())

def ftpGetFileTS (file):
    # read file modified timestamp - YYYYMMDDhhmmss
    mtime = gFtp.sendcmd ('MDTM ' + file).split()[1]
    return mtime


def ftpUpdFileTS (file, timeStr):
    # update file timestamp - YYYYMMDDhhmmss
    gFtp.sendcmd ("MFMT " + timeStr + " " + file)


def ftpWalk (path, preamble, dt = None):
    #   path - full path to start the walk
    #   preamble - first part of path to be ignored during compare
    def walk (dir):
        for item in gFtp.mlsd (dir):
            """
                [0] = file/dir name
                [1]['type'] = file / dir / pdir /cdir
                [1]['sizd'/'size'] = size in bytes
                [1]['modify'] = YYYYMMDDhhmmss
                [1]['unix.mode'] = '0711' / '0755'
                [1]['unix.uid']
                [1]['unix.gid']
                [1]['unique']
            """

            if item[0] in [".", "..", config['log']]: continue      # files to ignore
            if dir.endswith ("/"): dir = dir[:-1]

            lname = (dir + "/" + item[0])[2:]       #   get rid of ./
            fname = (path + "/" + lname)[len(preamble) + 1:]
            sl.prn (fname)

            if item[1]['type'] == 'dir':            # dir -> recurse, no print, no copy
                mtime = config['null']
                if os.path.basename(item[0]) not in config['excludes']:
                    walk (dir + "/" + item[0])

            else:                                   # file
                mtime = gFtp.sendcmd ('MDTM ' + lname)[4:]   #   mod time

                # fname = (path + "/" + lname)[len(preamble) + 1:]
                # sl.prn (fname)
                if (dt is None) or (mtime > dt):
                    sl.clr ()
                    print (mtime[:8] + "-" + mtime[8:] + " " + fname)
                    info.append ([fname, mtime])

                    if gWrite: ftp2Fs (fname, mtime)


    info = []
    sl = StatusLine ()

    gFtp.cwd (ftpStripPreamble (path))
    walk (".")
    if gWrite: fsUpdLog ()

    sl.clr ()
    info.sort ()
    return info


###################################################################################


def getArgs ():
    global gWrite, gSrc, gDst

    for arg in sys.argv[1:]:
        if arg == "-x":
            gWrite = True
        else:
            if gSrc is None: gSrc = arg
            else: gDst = arg


def chkArgs ():
    global gSrc, gDst

    if gDst is None:
        print ("Err: Dst not specified")
        return False

    if isFtp (config[gSrc]) and isFtp (config[gDst]):
        print ("Err: both ftp")
        return False

    return True


def getTS (d):
    # get .timestamp.log content from path d, if not found, return config['nullts']
    if isFtp (config[d]):           # get from ftp
        dir = ftpStripPreamble (config[d])
        ts = ftpRdLog (dir  + '/' + config['log'])

    else:                           # get from file
        ts = fsRdLog (config[d] + '/' + config['log'])

    return ts


def fs2Fs (fname, mtime):
    # copy file from fs -> fs, update timestamp
    # - fname = path to file, from the preamble
    pf = os.path.split (fname)                          # split path from filename

    srcFile = config[gSrc] + '/' + fname
    dstFolder = config[gDst]
    if pf[0]: dstFolder += '/' + pf[0]              # create dst folder if necessary
    dstFile = dstFolder + '/' + pf[1]
    Path (dstFolder).mkdir (parents = True, exist_ok = True)

    try: shutil.copyfile (srcFile, dstFile)             # create file
    except IOError as e: print (e, flush = True)

    ts = s2epoch (mtime)                                # update timestamp
    os.utime (dstFile, (ts, ts))


def ftp2Fs (fname, mtime):
    # copy file from ftp -> fs, update timestamp
    # - fname = path to file, from the preamble
    pf = os.path.split (fname)                          # split path from filename

    dstFolder = config[gDst]
    if pf[0]: dstFolder += '/' + pf[0]              # create dst folder if necessary
    dstFile = dstFolder + '/' + pf[1]
    Path (dstFolder).mkdir (parents = True, exist_ok = True)

    pFile = open (dstFile, "wb")                        # create file
    gFtp.retrbinary ("RETR " + fname, pFile.write)
    pFile.close ()

    ts = s2epoch (mtime)                                # update timestamp
    os.utime (dstFile, (ts, ts))


def fs2Ftp (fname, mtime):
    # copy file from fs -> ftp, update timestamp
    # - fname = path to file, from the preamble
    pf = os.path.split (fname)                          # split path from filename

    srcFile = config[gSrc] + '/' + fname
    dstFolder = ''
    if pf[0]: dstFolder = pf[0]              # create dst folder if necessary
    ftpMkPath (dstFolder)
    dstFile = pf[1]
    if dstFolder: dstFile = dstFolder + '/' + pf[1]

    # print (dstFile)
    pFile = open (srcFile, "rb")                    # open src file
    gFtp.storbinary ("STOR " + dstFile, pFile)      # store dst file
    gFtp.sendcmd ("MFMT " + mtime + " " + dstFile)  # update timestamp
    pFile.close ()


def go ():
    global gFtp, gTS

    getArgs ()
    if not chkArgs(): exit ()
    if isFtp (config[gSrc]) or isFtp (config[gDst]): gFtp = ftpConn ()
    gTS = getTS (gDst)

    if isFtp (config[gSrc]): ftpWalk (config[gSrc], config[gSrc], gTS)
    else: fsWalk (config[gSrc], config[gSrc], gTS)


go ()
