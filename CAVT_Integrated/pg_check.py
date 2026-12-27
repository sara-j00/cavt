"""Start a disposable loopback PostgreSQL with pgvector and test both suites."""
from pathlib import Path
import os,sys,secrets,subprocess,tempfile,socket
from contextlib import closing
import cavt_store as store
import archive
import assistant_service as service

def check(bin):
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        tmp=Path(tmp)
        password=secrets.token_hex(20)
        (tmp/"pass").write_text(password+"\n")
        def call(name,*args):
            subprocess.run([str(bin/(name+".exe")),*args],check=True)
        with socket.socket() as s:
            s.bind(("127.0.0.1",0))
            port=s.getsockname()[1]
        dat=tmp/"pg"
        call("initdb","-D",dat,"-U","postgres","--pwfile",tmp/"pass","-A","scram-sha-256","--no-locale","-E","UTF8")
        call("pg_ctl","-D",dat,"-l",tmp/"log","-o",f"-h 127.0.0.1 -p {port}","-w","start")
        try:
            url=f"postgresql://postgres:{password}@127.0.0.1:{port}/postgres"
            os.environ["CAVT_TEST_DATABASE_URL"]=url
            subprocess.run([sys.executable,"-X","utf8","-m","unittest","test_cavt_api"],check=True)
            archive.bootstrap(url)
            with closing(store.connect(url)) as db:
                assert "3 price offers" in service.respond(db,"employee","D002")["answer"]
                assert not service.respond(db,"employee","D007")["sources"]
                assert service.respond(db,"finance_manager","D007")["sources"]
                print("Postgres integration passed",flush=True)
        finally:
            call("pg_ctl","-D",dat,"-m","fast","-w","stop")

if __name__=="__main__":
    check(Path(sys.argv[1]))
