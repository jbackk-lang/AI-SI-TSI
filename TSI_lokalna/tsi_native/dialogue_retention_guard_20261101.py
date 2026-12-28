"""Track lost correct responses by request identity, independently of reading."""
def forgotten(previous,current):
    now={row['source']:row for row in current['outputs']}
    return [dict(source=row['source'],previous_text=row['text'],current_text=now.get(row['source'],{}).get('text'),
                 reason='previously_correct_response_lost')
            for row in previous['outputs'] if row['exact'] and not now.get(row['source'],{}).get('exact',False)]
