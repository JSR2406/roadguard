from vision.portfolio_geo import distance
def test_distance():
    assert distance((0,0),(0,0))==0
    assert 111000<distance((0,0),(0,1))<112000
