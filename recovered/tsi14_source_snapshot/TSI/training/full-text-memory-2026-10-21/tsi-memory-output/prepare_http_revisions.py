from pathlib import Path
p=Path('work/tsi-memory-output/check_http.py');s=p.read_text(encoding='utf-8');s=s.replace("'Co ma Anna?']", "'Zamień parasol na bilet','Co ma Dorota?','Cofnij','Co ma Dorota?','Co ma Anna?']");s=s.replace("assert report['first_source_retrieved']", "assert report['first_source_retrieved']\nassert 'bilet' in results[3]['answer'].casefold()\nassert 'parasol' in results[5]['answer'].casefold()")
s=s.replace("http-check.json", "http-revision-check.json");Path('work/tsi-memory-output/check_http_revisions.py').write_text(s,encoding='utf-8')
