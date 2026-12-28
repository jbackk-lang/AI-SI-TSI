"""Right-triangle trigonometry with exact unit and degeneracy checks."""
import sympy as s
from angle_relations import degrees
from geometry_measurements import number,unit

def functions(angle):
    rad=s.pi*angle/180;sin=s.simplify(s.sin(rad));cos=s.simplify(s.cos(rad))
    result={'sin':{'defined':True,'exact':str(sin),'approx':str(s.N(sin,10))},'cos':{'defined':True,'exact':str(cos),'approx':str(s.N(cos,10))}}
    for name,num,den in [('tan',sin,cos),('cot',cos,sin)]:
        result[name]={'defined':False,'reason':'Mianownik jest równy zero.'} if den==0 else {'defined':True,'exact':str(s.simplify(num/den)),'approx':str(s.N(num/den,10))}
    return result

def run(request):
    mode=request.get('mode','functions')
    if mode=='functions':
        angle=degrees(request.get('angle'),request.get('angle_unit','deg'))
        if not 0<=angle<=90:raise ValueError('Ten etap obejmuje kąty od 0° do 90°. Pozostałe ćwiartki będą osobną lekcją.')
        return {'status':'solved','angle_degrees':str(angle),'functions':functions(angle),'verified':s.simplify(s.sin(s.pi*angle/180)**2+s.cos(s.pi*angle/180)**2-1)==0,'scope':'Dokładne funkcje dla kąta 0–90°. Wartości graniczne nie tworzą niezdegenerowanego trójkąta prostokątnego.','method':'exact_trigonometric_teacher','learned_arithmetic':False}
    output=request.get('output_unit','cm');factor=unit(output,1).factor
    if mode=='legs':
        legs=request.get('legs',{})
        if not isinstance(legs,dict) or set(legs)!={'opposite','adjacent'}:raise ValueError('Podaj obie przyprostokątne: naprzeciw kąta i przy kącie.')
        a,b=[number(legs[key].get('value'))*unit(legs[key].get('unit',''),1).factor for key in ('opposite','adjacent')]
        if a<=0 or b<=0:raise ValueError('Przyprostokątne muszą być dodatnie.')
        c=s.sqrt(a*a+b*b);angle=s.atan(a/b)*180/s.pi
    elif mode=='angle_side':
        angle=degrees(request.get('angle'),request.get('angle_unit','deg'))
        if not 0<angle<90:raise ValueError('Do wyznaczenia boków trójkąta potrzebny jest kąt ostry: większy od 0° i mniejszy od 90°.')
        value=number(request.get('known_value'))*unit(request.get('known_unit',''),1).factor
        if value<=0:raise ValueError('Długość boku musi być dodatnia.')
        rad=s.pi*angle/180;role=request.get('known_role')
        if role=='hypotenuse':c=value;a=c*s.sin(rad);b=c*s.cos(rad)
        elif role=='opposite':a=value;c=a/s.sin(rad);b=c*s.cos(rad)
        elif role=='adjacent':b=value;c=b/s.cos(rad);a=c*s.sin(rad)
        else:raise ValueError('Wybierz rolę znanego boku.')
    else:raise ValueError('Nieznane ćwiczenie trygonometrii.')
    ratios={'sin':a/c,'cos':b/c,'tan':a/b,'cot':b/a}
    results={key:{'defined':True,'exact':str(s.simplify(value)),'approx':str(s.N(value,10))} for key,value in ratios.items()}
    return {'status':'solved','angle_degrees':str(s.simplify(angle)),'angle_approx':str(s.N(angle,10)),'sides':{key:{'exact':str(s.simplify(value/factor)),'approx':str(s.N(value/factor,10)),'unit':output} for key,value in [('opposite',a),('adjacent',b),('hypotenuse',c)]},'functions':results,'plot':{'opposite':float(a/factor),'adjacent':float(b/factor)},'verified':s.simplify(a*a+b*b-c*c)==0,'scope':'Role przyprostokątnych odnoszą się do wybranego kąta ostrego. Przeciwprostokątna leży naprzeciw kąta prostego. Obliczenia i przeliczenia wykonuje dokładny nauczyciel.','method':'exact_right_triangle_teacher','learned_arithmetic':False}
