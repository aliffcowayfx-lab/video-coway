"""Shared timing: voice offset, total length and the corrected word list (film time)."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
OFF = 0.30          # voice starts 0.3 s in, after the opening hit
TOTAL = 26.4        # film length (s)
FPS = 30
# hand-corrected transcript (Whisper heard "Coway" as "Kowei"); times from Whisper, in voice time
WORDS = [
 ("LAST",0.0,0.22),("CALL",0.22,0.5),("untuk",0.5,0.8),("bulan",0.8,1.28),("ni",1.28,1.38),
 ("Semua",1.38,2.26),("produk",2.26,2.42),("Coway",2.42,2.88),("hanya",2.88,3.18),("RM20",3.18,4.14),("sebulan",4.14,4.82),
 ("Massage",4.82,5.6),("chair,",5.6,5.84),("aircon,",6.08,6.58),("penapis",6.76,7.16),("air,",7.16,7.38),
 ("penapis",7.6,7.98),("udara,",7.98,8.44),("outdoor",8.48,8.78),("filter,",8.78,9.16),("set",9.5,9.82),("tilam,",9.82,10.36),
 ("peti",10.4,10.72),("ais,",10.72,10.96),("sampai",11.06,11.5),("washer",11.5,11.92),("dryer",11.92,12.24),
 ("Ya,",12.24,12.92),("semua",13.14,13.62),("RM20",13.62,14.6),("je!",14.6,14.88),
 ("Tapi",14.88,15.5),("tawaran",15.5,16.14),("ni",16.14,16.28),("bulan",16.28,16.82),("ni",16.82,16.96),("sahaja",16.96,17.38),
 ("Mesej",17.38,18.04),("saya",18.04,18.22),("sekarang",18.22,18.56),("@epyxcoway",18.56,20.08),("di",20.08,20.28),
 ("011-5110",20.28,22.2),("9343",22.2,23.86),
 ("Sebelum",23.86,24.58),("terlambat!",24.58,25.0),
]
def words():
    return [(w, round(s + OFF, 3), round(e + OFF, 3)) for w, s, e in WORDS]
def t(word, n=1):
    """film time of the n-th occurrence of word"""
    k = 0
    for w, s, e in words():
        if w.strip(",!").lower() == word.lower():
            k += 1
            if k == n: return s
    raise KeyError(word)
