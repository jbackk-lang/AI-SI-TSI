import verify_direct as verification
from experience_replay import RUN,DEST

if __name__=='__main__':
 verification.RUN=RUN
 verification.DEST=DEST
 verification.main(require_complete_threshold=True)
