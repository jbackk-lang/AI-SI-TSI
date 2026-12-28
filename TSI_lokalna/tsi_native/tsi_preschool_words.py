"""First step: read short words; meaning and grammar lessons follow separately."""
def word_lessons():
    known=('kot','pies','dom','las','nos','oko','ser','rak')
    novel=('ryba','kura','woda','ręka')
    return dict(train=[dict(id='read-'+w,intent='read_word',text=w,answer=w) for w in known],
        dev=[dict(id='capital-'+w,intent='read_word',text=w.capitalize(),answer=w) for w in known],
        held=[dict(id='new-'+w,intent='read_word',text=w,answer=w) for w in novel])
