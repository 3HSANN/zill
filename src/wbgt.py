import numpy as np
def wbgt_simple(t_c, rh):
    e = rh/100 * 6.105 * np.exp(17.27*t_c/(237.7+t_c))  # vapour pressure, hPa
    return 0.567*t_c + 0.393*e + 3.94