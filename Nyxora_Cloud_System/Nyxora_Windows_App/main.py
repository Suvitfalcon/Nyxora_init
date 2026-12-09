"""Run Nyxora as a desktop window, or use --browser for the local dashboard."""
import argparse
import os
import threading
import webbrowser
from nyxora.server import App, make_server

def main():
    parser=argparse.ArgumentParser(description='Nyxora local secret exposure monitor')
    parser.add_argument('--browser',action='store_true',help='Open in your default browser')
    parser.add_argument('--headless',action='store_true',help='Run agent only; does not display a dashboard login URL')
    args=parser.parse_args()
    app=App()
    try:
        server=make_server(app)
    except OSError:
        print('Cannot start: port 8765 is in use. Close another Nyxora instance and retry.')
        app.close()
        return 1
    server_thread=threading.Thread(target=server.serve_forever,daemon=True)
    server_thread.start()
    app.monitor.start()
    url='http://127.0.0.1:8765/login'
    print('Nyxora is running locally. Keep this window open; Ctrl+C stops monitoring.')
    print('Only selected folders and explicitly enabled sources are inspected.')
    try:
        if not args.browser and not args.headless and os.name=='nt':
            try:
                import webview
                webview.settings['ALLOW_DOWNLOADS']=True
                webview.create_window('Nyxora | Secret Exposure Monitor',url,width=1440,height=940,min_size=(1000,680))
                webview.start(private_mode=True)
                return 0
            except Exception:
                print('Desktop renderer unavailable. Opening the local browser dashboard instead.')
        if not args.headless:
            webbrowser.open(url)
        while True:
            server_thread.join(1)
    except KeyboardInterrupt:
        print('\nStopping Nyxora.')
    finally:
        server.shutdown()
        server.server_close()
        app.close()
    return 0

if __name__=='__main__':
    raise SystemExit(main())
