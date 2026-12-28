"""Strict cardinal number phrases (0..999), used identically by roles and neural features."""
import re,unicodedata
PL={word:value for value,words in [
 (0,'zero'),(1,'jeden jedna jedno'),(2,'dwa dwie'),(3,'trzy'),(4,'cztery'),(5,'piec'),(6,'szesc'),(7,'siedem'),(8,'osiem'),(9,'dziewiec'),
 (10,'dziesiec'),(11,'jedenascie'),(12,'dwanascie'),(13,'trzynascie'),(14,'czternascie'),(15,'pietnascie'),(16,'szesnascie'),(17,'siedemnascie'),(18,'osiemnascie'),(19,'dziewietnascie'),
 (20,'dwadziescia'),(30,'trzydziesci'),(40,'czterdziesci'),(50,'piecdziesiat'),(60,'szescdziesiat'),(70,'siedemdziesiat'),(80,'osiemdziesiat'),(90,'dziewiecdziesiat'),
 (100,'sto'),(200,'dwiescie'),(300,'trzysta'),(400,'czterysta'),(500,'piecset'),(600,'szescset'),(700,'siedemset'),(800,'osiemset'),(900,'dziewiecset')
] for word in words.split()}
for number,forms in {
 1:'jednego jednej jednemu jednym jedna',2:'dwoch dwom dwoma dwiema',
 3:'trzech trzem trzema',4:'czterech czterem czterema',5:'pieciu piecioma',
 6:'szesciu szescioma',7:'siedmiu siedmioma',8:'osmiu osmioma',9:'dziewieciu dziewiecioma',
 10:'dziesieciu dziesiecioma',11:'jedenastu jedenastoma',12:'dwunastu dwunastoma',
 13:'trzynastu trzynastoma',14:'czternastu czternastoma',15:'pietnastu pietnastoma',
 16:'szesnastu szesnastoma',17:'siedemnastu siedemnastoma',18:'osiemnastu osiemnastoma',19:'dziewietnastu dziewietnastoma',
 20:'dwudziestu dwudziestoma',30:'trzydziestu trzydziestoma',40:'czterdziestu czterdziestoma',
 50:'piecdziesieciu piecdziesiecioma',60:'szescdziesieciu szescdziesiecioma',70:'siedemdziesieciu siedemdziesiecioma',80:'osiemdziesieciu osiemdziesiecioma',90:'dziewiecdziesieciu dziewiecdziesiecioma',
}.items():
 PL.update({form:number for form in forms.split()})
EN={word:value for value,word in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
EN.update(dict(zip('twenty thirty forty fifty sixty seventy eighty ninety'.split(),range(20,100,10))))

def value(words):
    negative=words[0]=='minus'
    if negative:words=words[1:]
    if not words or 'minus' in words:return None
    if all(w in PL for w in words):
        numbers=[PL[w] for w in words];hundreds=numbers.pop(0) if numbers[0]>=100 else 0
    elif all(w in EN or w=='hundred' for w in words):
        hundreds=0
        if len(words)>=2 and words[1]=='hundred' and words[0] in EN and 1<=EN[words[0]]<=9:
            hundreds=EN[words[0]]*100;words=words[2:]
        if any(w not in EN for w in words):return None
        numbers=[EN[w] for w in words]
    else:return None
    if not numbers:tail=0
    elif len(numbers)==1 and 0<=numbers[0]<100:tail=numbers[0]
    elif len(numbers)==2 and numbers[0] in range(20,100,10) and 1<=numbers[1]<=9:tail=sum(numbers)
    else:return None
    number=hundreds+tail
    return -number if negative else number

def normalize(text):
    text=''.join(c for c in unicodedata.normalize('NFKD',text.casefold().replace('ł','l')) if not unicodedata.combining(c))
    text=re.sub(r'\bminus\s+(?=\d)','-',text)
    names='|'.join(sorted(set(PL)|set(EN)|{'minus','hundred'},key=lambda x:-len(x)))
    pattern=r'\b(?:'+names+r')(?:\s+(?:'+names+r'))*\b'
    def replace(match):
        number=value(match[0].split())
        return match[0] if number is None else str(number)
    return re.sub(pattern,replace,text)
