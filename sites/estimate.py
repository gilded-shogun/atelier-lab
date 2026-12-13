"""Offline batch estimates with the same rates as Atelier. Run python estimate.py 65 capital furniture light"""
import sys
rates={'cosmetic':6500,'capital':14500,'design':23000}
def quote(area,finish,options):
    if not 20<=area<=220 or set(options)-{'light','furniture'}: raise ValueError('Check area and options')
    return area*rates[finish]+700*area*('light' in options)+180000*('furniture' in options)
if __name__=='__main__':
    print(quote(int(sys.argv[1]),sys.argv[2],sys.argv[3:]),'RUB')
