NULL v0.4 ONLINE — publikacja gry bez VPN i bez instalacji dla graczy

1. Rozpakuj paczkę. W przeglądarce utwórz repozytorium na github.com.
2. W repozytorium: Add file > Upload files. Prześlij index.html, server.py,
   render.yaml i README_PL.txt. Zatwierdź Commit changes.
3. Wejdź na dashboard.render.com, utwórz konto i wybierz New > Web Service.
4. Połącz repozytorium. Ustaw Language/Runtime: Python 3, plan: Free,
   Build Command: python -m py_compile server.py
   Start Command: python server.py
   Health Check Path: /health (opcjonalnie).
5. Deploy Web Service. Po udanym wdrożeniu skopiuj prawdziwy adres onrender.com.
   Wyślij adres znajomym. Nie trzeba instalować Pythona ani VPN na ich komputerach.

W grze: wpisz nazwę, CREATE PARTY, COPY INVITE lub prześlij kod. Znajomy
wchodzi pod ten sam adres, wpisuje kod (link z zaproszeniem wypełnia go
automatycznie), JOIN PARTY. Wszyscy klikają READY, host klika START GAME.
Od 2 do 4 graczy. Po starcie nie można dołączać do trwającej rundy.

Singleplayer: index.html można otworzyć offline. Multiplayer wymaga działającego
serwera. Test lokalny opcjonalnie: python server.py i http://localhost:8765.
W razie problemów z grafiką wybierz Compatibility przed wejściem do pokoju;
jeśli strona się przeładuje, kliknij CREATE/JOIN ponownie.

Ograniczenia: prototyp dla zaufanych znajomych, bez kont i pełnego anti-cheat.
Pokoje są w pamięci, znikają po restarcie hostingu lub odejściu graczy.
Darmowy Render może usypiać serwer i ma limity. Nie wystawiaj bez zmian jako
publicznej gry masowej. Wersja nie jest jeszcze wdrożona w internecie.
