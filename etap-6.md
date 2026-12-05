# Kwita na AWS: instrukcja wdrożenia studenckiego

Cel: jedna mała instancja EC2 z Nginx i Gunicornem, prywatny RDS PostgreSQL, prywatny bucket S3 i jedna dystrybucja CloudFront. To konfiguracja demonstracyjna, bez wysokiej dostępności; awaria EC2 oznacza przerwę. Instrukcja nie tworzy zasobów. Przykładowe nazwy domen zastąp własnymi.

## 1. Najpierw konto i budżet

- Włącz MFA, nie pracuj kontem root. Wybierz jeden region dla EC2, RDS i S3. Sprawdź dostępność klas, ceny i podatki dla swojego regionu. CloudFront działa globalnie.
- W **Billing → Free Tier / Credits** sprawdź plan, datę wygaśnięcia i pozostałe kredyty. Nie zakładaj, że etykieta „Free tier eligible” oznacza rachunek 0. Nie zweryfikowano tu stawek na żywo ani uprawnień Twojego konta.
- **Konta sprzed 15 lipca 2025:** dawne limity 12-miesięczne (np. kwalifikowane mikroinstancje EC2 i Single-AZ RDS, ograniczony EBS i S3) nie są bezterminowe. W grudniu 2026 okres 12 miesięcy dla takich kont już minął. Nie planuj takiego wdrożenia według starych porad o „750 darmowych godzinach”.
- **Nowe konta od 15 lipca 2025:** oferta startowa przewiduje do 200 USD kredytów (nie całość automatycznie). Free Plan trwa do 6 miesięcy lub do wyczerpania kredytów, z ograniczeniami usług. Na Paid Plan koszty niepokryte kredytami podlegają rozliczeniu. Sprawdź uprawnienia, terminy i warunki **przed** utworzeniem instancji lub zmianą planu.
- **Co może być darmowe:** IAM i security groups nie mają osobnej opłaty. CloudFront ma oferty z darmowymi limitami; sprawdź, jaki model cenowy wybierasz i czy obejmuje powiązane usługi. EC2 (czas), EBS (GB), publiczny IPv4 (czas), RDS (czas, dysk, kopie), S3 (dane i żądania), DNS i transfer licz osobno, chyba że wybrana oferta wyraźnie je pokrywa. Kredyt pokrywający opłatę nie oznacza, że usługa jest darmowa.
- Utwórz AWS Budget, np. 5 USD/miesiąc, z alertami rzeczywistymi 50/80/100% i prognozą 100%. Sprawdź adres e-mail. Budżet ostrzega z opóźnieniem, **nie odcina wydatków**. W Pricing Calculator oszacuj miesiąc ciągłej pracy. Otaguj zasoby `Project=Kwita`. Nie dodawaj NAT Gateway, ALB, Multi-AZ, płatnego WAF ani dodatkowych instancji na potrzeby tego wariantu.

## 2. Sieć i security groups

W jednej VPC włącz DNS resolution/hostnames. Dla EC2 wybierz publiczną podsieć z trasą `0.0.0.0/0 → Internet Gateway` i publicznym IPv4. Dla RDS przygotuj grupę prywatnych podsieci w co najmniej dwóch różnych strefach dostępności; sama baza może działać w Single-AZ. RDS nie potrzebuje trasy przez NAT do komunikacji z EC2.

| Grupa | Ruch przychodzący | Dlaczego |
|---|---|---|
| `kwita-web` (EC2) | TCP 443 ze **zbioru prefiksów zarządzanego przez AWS** `com.amazonaws.global.cloudfront.origin-facing` | CloudFront dociera po HTTPS do Nginx. Przy dodawaniu reguły sprawdź quota SG dla wagi prefix list. |
| `kwita-web` | Opcjonalnie TCP 22 tylko z Twojego `IP/32`; alternatywnie Session Manager z odpowiednią rolą i łącznością wychodzącą | Administracja; nigdy SSH z całego internetu. |
| `kwita-db` (RDS) | TCP 5432, **źródło = grupa `kwita-web`**, nie adres IP laptopa | Tylko backend łączy się z bazą. |

Nie otwieraj na świat 5432, 8000 ani 5173. Dla startu można zachować domyślny egress EC2; przy ograniczaniu zachowaj dostęp do RDS, aktualizacji, DNS i potrzebnych usług AWS. Prefix list dopuszcza również inne dystrybucje CloudFront: w kroku 5 dodasz dodatkową ochronę originu.

## 3. RDS PostgreSQL

W RDS wybierz PostgreSQL w wersji objętej standardowym wsparciem, Single-AZ, najmniejszą odpowiednią klasę i mały wolumen ogólnego przeznaczenia. **Public access: No**, grupa podsieci i SG z kroku 2. Włącz szyfrowanie, krótki uzasadniony okres backupu i świadomie ustaw limit autoscalingu dysku lub go wyłącz. Nie włączaj dodatkowo płatnego monitoringu bez sprawdzenia ceny.

Z management hosta EC2 połącz się szyfrowanym połączeniem jako administrator bazy; utwórz osobną rolę logowania `kwita_app` i bazę `kwita` z tą rolą jako właścicielem. Hasło ustaw interaktywnie (np. `\password kwita_app` w `psql`), nie w historii poleceń. Konto aplikacji musi móc tworzyć tabele dla migracji, ale nie powinno być administratorem RDS. Zapisz **endpoint DNS** bazy, nie jej IP.

## 4. Backend na EC2

1. Uruchom jedną niewielką instancję Linux z szyfrowanym EBS. Użyj roli IAM zamiast kluczy w repozytorium. Zainstaluj Nginx i wspieranego Pythona zgodnego z projektem (np. 3.13 z modułem `venv`). Wgraj kod do `/srv/kwita` i uruchamiaj usługę jako osobny nieuprzywilejowany użytkownik `kwita`.
2. Obecny `backend/Dockerfile` i Compose uruchamiają **deweloperski** `runserver`. Nie używaj ich wprost jako publicznego serwera. W `backend/` utwórz `.venv`, zainstaluj `requirements.txt` i Gunicorn; po weryfikacji zapisz sprawdzoną wersję Gunicorna w zależnościach wdrożeniowych.
3. Na EC2 przygotuj `/etc/kwita/backend.env`, poza repo, z dostępem wyłącznie dla uprawnionych użytkowników. Przykład kluczy (wartości w nawiasach zastąp, to nie są sekrety do skopiowania):

```dotenv
DJANGO_SECRET_KEY=<nowy-losowy-staly-sekret-produkcyjny>
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=origin.twoja-domena.pl
POSTGRES_DB=kwita
POSTGRES_USER=kwita_app
POSTGRES_PASSWORD=<haslo-roli-kwita_app>
POSTGRES_HOST=<endpoint-RDS>
POSTGRES_PORT=5432
PGSSLMODE=verify-full
PGSSLROOTCERT=/etc/kwita/rds-global-bundle.pem
```

Pobierz aktualny [pakiet CA RDS od AWS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html). `verify-full` weryfikuje certyfikat i nazwę endpointu. `DJANGO_ALLOWED_HOSTS` zawiera nazwy bez `https://`, bez ścieżek i bez `*`. W tym wariancie CloudFront wysyła do Django host **originu**, nie publiczny host frontendu. Nie kopiuj lokalnego `.env` ani sekretów do S3, zmiennych `VITE_*` czy paczki JS.

4. Przed startem ustaw w produkcyjnych ustawieniach Django `SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')`, `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`. Ufaj temu nagłówkowi tylko dlatego, że Gunicorn nasłuchuje na loopback, a Nginx sam **nadpisuje** nagłówek. Po sprawdzeniu HTTPS ustaw `SECURE_SSL_REDIRECT = True`. Sprawdź raport `check --deploy`; HSTS wprowadzaj dopiero po przetestowaniu certyfikatu i odnowień. Ta instrukcja wystawia tylko `/api/`, nie panel administracyjny ani jego statyczne zasoby.
5. Uruchom z tym samym środowiskiem co usługa `python manage.py check --deploy`, następnie `python manage.py migrate --noinput` i `python manage.py showmigrations expenses` w `backend/`. Najprościej w systemd użyć `EnvironmentFile=/etc/kwita/backend.env`, `WorkingDirectory=/srv/kwita/backend`, `User=kwita`, `ExecStartPre=/srv/kwita/backend/.venv/bin/python manage.py migrate --noinput` (jedna instancja) i `ExecStart=/srv/kwita/backend/.venv/bin/gunicorn --bind 127.0.0.1:8000 config.wsgi:application`. Dodaj `Restart=on-failure`, sekcję `[Install]` z `WantedBy=multi-user.target`, przeładuj systemd i włącz usługę. Do ręcznych poleceń również załaduj zmienne, nie drukując sekretów. Przed migracją istniejących danych wykonaj kopię.

## 5. HTTPS dla originu API

Utwórz rekord A `origin.twoja-domena.pl` → publiczny IPv4 EC2. Potrzebujesz kontrolowanej domeny; publiczny adres po zwykłym stop/start może się zmienić. Stabilny Elastic IP też jest płatnym publicznym IPv4. Zainstaluj na EC2 zaufany certyfikat dla tej nazwy, np. Let's Encrypt z walidacją **DNS-01** i odnowieniem automatycznym. Pozwala to zostawić port 80 zamknięty. Strefa Route 53 nie jest obowiązkowa, możesz użyć istniejącego DNS.

W Nginx ustaw `listen 443 ssl`, `server_name origin.twoja-domena.pl`, certyfikat z pełnym łańcuchem i klucz. Dla `location /api/` ustaw `proxy_pass http://127.0.0.1:8000;` **bez końcowego ukośnika**, `proxy_set_header Host $host;` i `proxy_set_header X-Forwarded-Proto https;`. Pozostałe ścieżki zwracają 404. Na poziomie serwera odrzuć żądania bez poprawnego losowego nagłówka originu, np. `if ($http_x_kwita_origin != "<sekret-originu>") { return 403; }`. Wartość przechowuj poza repo; identyczną ustaw w CloudFront jako custom origin header `X-Kwita-Origin`. Nie jest to token użytkownika ani zamiennik JWT. Sprawdź `nginx -t`, przeładuj Nginx i przetestuj odnowienie TLS.

## 6. Frontend → S3

Z katalogu `frontend/` uruchom `npm ci` i `npm run build`. Na AWS wysyłasz **zawartość `dist/`**, nie repozytorium, `node_modules`, plików `.env` ani serwera Vite. Utwórz bucket z Block Public Access, wyłączonymi ACL i domyślnym szyfrowaniem. Nie włączaj S3 Website Hosting. Poniżej podstaw nazwę swojego bucketa. Najpierw wgraj zasoby, potem HTML odsyłający do nowych nazw:

```bash
aws s3 sync dist/assets/ s3://NAZWA-BUCKETA/assets/ --cache-control 'public,max-age=31536000,immutable'
aws s3 cp dist/index.html s3://NAZWA-BUCKETA/index.html --cache-control 'no-cache'
```

Jeżeli później dodasz inne pliki publiczne, również je prześlij. Nie usuwaj natychmiast poprzednich hashowanych plików JS — otwarte karty mogą nadal ich potrzebować.

## 7. CloudFront: jedna domena, dwa originy

1. Domyślny origin: **endpoint REST S3** wybrany z listy bucketów, z Origin Access Control (OAC), podpisywanie zawsze. Zastosuj sugerowaną politykę bucketa: `s3:GetObject` dla `cloudfront.amazonaws.com`, ograniczone warunkiem `AWS:SourceArn` do ARN tej dystrybucji. Nie dawaj publicznego odczytu ani zapisu. Ustaw default root object `index.html`.
2. Dodatkowy origin: `origin.twoja-domena.pl`, **HTTPS only**, bez origin path, z sekretnym nagłówkiem z kroku 5. Certyfikat Nginx musi pasować do tej nazwy.
3. Behavior **`/api/*`** przed domyślnym: origin EC2, wszystkie metody (`GET, HEAD, OPTIONS, PUT, POST, PATCH, DELETE`), cache policy **CachingDisabled**, origin request policy **AllViewerExceptHostHeader**. W ten sposób m.in. `Authorization` i query string docierają do Django, a `Host` odpowiada nazwie originu. **Nie cache'uj odpowiedzi użytkowników ani tokenów**. Viewer protocol: HTTPS only dla API. Dla domyślnego behavior S3: GET/HEAD, redirect HTTP to HTTPS, polityka cache z minimum TTL 0, żeby respektować nagłówki HTML.
4. React Router obsługuje `/groups/123` w przeglądarce, ale S3 nie ma takiego pliku. Dodaj do **domyślnego behavior** funkcję CloudFront na `viewer-request`, opublikuj i przypnij jej wersję LIVE:

```js
function handler(event) {
  var req = event.request;
  if (/^\/(?:login|register|groups(?:\/\d+)?)\/?$/.test(req.uri)) req.uri = '/index.html';
  return req;
}
```

Nie zamieniaj globalnie błędów 403/404 na `index.html`: ukryłoby to prawdziwe błędy API. Przy kolejnych wdrożeniach unieważniaj zmieniony HTML w razie potrzeby, nie rutynowo `/*`.

5. Poczekaj na stan **Deployed**. Użyj adresu HTTPS dystrybucji, np. `https://d…cloudfront.net`. Dla własnej domeny frontendowej dodaj alternate domain name, certyfikat ACM w **us-east-1** i rekord DNS do dystrybucji. To osobny certyfikat od certyfikatu Nginx.

### Dlaczego tutaj nie trzeba włączać CORS?

W `frontend/src/api.js` obie instancje axios mają `baseURL: '/api/'`. Strona i żądania mają dla przeglądarki ten sam schemat, host i port; CloudFront kieruje je do różnych usług za kulisami. Nie dodawaj `Access-Control-Allow-Origin: *`, nie włączaj CORS na buckecie i nie przepisuj adresu API na adres EC2. Lokalny proxy Vite **nie działa w buildzie** — zastępuje go behavior `/api/*`.

**Alternatywa, jeśli świadomie rozdzielisz domeny:** skonfiguruj obie instancje axios na pełny adres HTTPS API przed buildem; dodaj `django-cors-headers`, aplikację `corsheaders` i `CorsMiddleware` przed `CommonMiddleware`. W `CORS_ALLOWED_ORIGINS` podaj dokładnie origin frontendu z `https://`, bez ścieżki. Pozwól na preflight `OPTIONS` i nagłówek `Authorization`; sprawdź je z rzeczywistej domeny przeglądarki. `ALLOWED_HOSTS` nadal zawiera host **API**. CORS nie zastępuje JWT ani uprawnień. Przy obecnym JWT Bearer nie trzeba włączać cross-origin cookies. `CSRF_TRUSTED_ORIGINS` to osobna opcja potrzebna w odpowiednim przepływie z sesją/cookies, a nie rozwiązanie błędu CORS.

## 8. Test odbiorczy i diagnoza

- Otwórz HTTPS frontendu i odśwież bezpośrednio `/login`. `curl -i https://TWOJA-DYSTRYBUCJA/api/groups/` bez tokenu powinien dać **401 z JSON**, nie HTML ani listę grup.
- Zarejestruj dwa konta, zaloguj się, utwórz grupę, dodaj drugą osobę, zapisz `10.00` z równym podziałem. Oczekuj jednego przelewu `5.00`. Sprawdź po odświeżeniu strony oraz na innym koncie spoza grupy.
- `400 DisallowedHost`: porównaj `Host` przesłany przez CloudFront z `DJANGO_ALLOWED_HOSTS`. `502`: sprawdź DNS i certyfikat originu, Nginx i Gunicorn. `504`: sprawdź SG EC2 i dostępność originu. Timeout migracji: sprawdź RDS endpoint, SG i routing; błąd hasła: rolę i nazwę bazy. HTML zamiast JSON: skontroluj behavior `/api/*` i przepisywanie ścieżek. Nie publikuj tokenów ani wpisów z pliku środowiska w logach.

## 9. Po prezentacji — jak zatrzymać koszty

1. Zapisz potrzebne dane. Usuń albo wyłącz i następnie usuń dystrybucję; usuń niepotrzebne funkcje, polityki i logi. Sprawdź warunki rozliczenia wybranego planu CloudFront.
2. Opróżnij i usuń bucket (przy versioningu również wersje i delete markers). Usuń rekordy DNS. Usuń niepotrzebną płatną hosted zone; osobno sprawdź odnowienie domeny.
3. Zakończ EC2. Sprawdź pozostawione EBS, snapshoty, Elastic IP i grupy logów CloudWatch. Samo zatrzymanie instancji nie usuwa dysku.
4. Usuń RDS po świadomej decyzji o kopii końcowej. Zachowane snapshoty i backupy mogą kosztować. Samo zatrzymanie RDS jest tymczasowe: zwykle po 7 dniach AWS uruchamia instancję ponownie.
5. Sprawdź Billing/Cost Explorer po aktualizacji danych, także w innych używanych regionach. Zostaw alerty budżetowe aktywne.

### Oficjalne źródła do sprawdzenia w dniu wdrożenia

- [Free Tier i zasady planów](https://aws.amazon.com/free/) · [FAQ](https://aws.amazon.com/free/free-tier-faqs/) · [Pricing Calculator](https://calculator.aws/)
- [RDS PostgreSQL](https://aws.amazon.com/rds/postgresql/pricing/) · [EC2](https://aws.amazon.com/ec2/pricing/on-demand/) · [publiczne IPv4 i NAT](https://aws.amazon.com/vpc/pricing/)
- [CloudFront](https://aws.amazon.com/cloudfront/pricing/) · [S3](https://aws.amazon.com/s3/pricing/) · [AWS Budgets](https://aws.amazon.com/aws-cost-management/aws-budgets/)
