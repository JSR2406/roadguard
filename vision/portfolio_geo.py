import math
def distance(a,b):
    if any(not math.isfinite(v) for v in (*a,*b)) or any(abs(p[0])>90 or abs(p[1])>180 for p in (a,b)): raise ValueError("invalid coordinates")
    lat1,lon1,lat2,lon2=map(math.radians,(*a,*b))
    h=math.sin((lat2-lat1)/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 6371000*2*math.asin(math.sqrt(min(1,max(0,h))))
