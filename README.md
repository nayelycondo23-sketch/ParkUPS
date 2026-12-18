\# PARKUPS

\## Sistema distribuido de gestión y monitorización de estacionamientos



\### 1. Descripción del proyecto



ParkUPS es un sistema distribuido desarrollado en Python que permite gestionar y monitorizar el acceso de vehículos a diferentes zonas de estacionamiento. Su arquitectura está compuesta por un servidor central, varias garitas, un panel de monitorización y un cliente administrativo.



El sistema utiliza comunicación TCP para el envío de eventos y solicitudes administrativas, UDP para la transmisión de estados y latidos de actividad, y PostgreSQL para almacenar de forma persistente el historial de eventos.



\### 2. Arquitectura del sistema



El proyecto está compuesto por los siguientes componentes:



\- \*\*Servidor central:\*\* recibe y procesa los eventos enviados por las garitas, administra las comunicaciones y registra la información en PostgreSQL.

\- \*\*Garitas:\*\* representan los puntos de acceso al estacionamiento y envían eventos y señales de actividad al servidor central.

\- \*\*Panel:\*\* recibe actualizaciones del sistema y muestra el estado de las garitas y las zonas.

\- \*\*Cliente administrativo:\*\* permite consultar el historial y ejecutar operaciones administrativas.

\- \*\*PostgreSQL:\*\* almacena los eventos aceptados y rechazados para garantizar la persistencia de la información.



\### 3. Tecnologías utilizadas



\- Python 3.12.

\- Flask y bibliotecas de comunicación utilizadas por los componentes.

\- Docker y Docker Compose.

\- PostgreSQL 16.

\- TCP y UDP.

\- Git y GitHub.



\### 4. Estructura del proyecto



```text

ParkUPS/

├── admin/

│   ├── Dockerfile

│   └── cliente\_admin.py

├── central/

│   ├── Dockerfile

│   └── servidor.py

├── comun/

│   └── protocolo.py

├── database/

│   └── init.sql

├── garita/

│   ├── Dockerfile

│   └── simulador.py

├── panel/

│   ├── Dockerfile

│   └── cliente\_panel.py

├── .dockerignore

├── .env.example

├── .gitignore

└── compose.yaml

```



\### 5. Requisitos previos



Para ejecutar el proyecto se requiere:



\- Docker Desktop instalado y en funcionamiento.

\- Docker Engine iniciado.

\- Docker Compose disponible.

\- Git para obtener el repositorio.



\### 6. Configuración del proyecto



Clonar el repositorio:



```bash

git clone https://github.com/nayelycondo23-sketch/ParkUPS.git

cd ParkUPS

```



Crear el archivo de configuración a partir del ejemplo:



```powershell

Copy-Item .env.example .env

```



Editar el archivo `.env` y configurar las variables necesarias para la conexión con PostgreSQL y los puertos del sistema. Se debe utilizar una contraseña propia y mantener este archivo fuera del repositorio.



\### 7. Construcción y ejecución



Para construir las imágenes e iniciar el sistema con tres instancias de garita:



```bash

docker compose up -d --build --scale garita=3

```



Consultar el estado de los servicios:



```bash

docker compose ps

```



Consultar los registros del panel:



```bash

docker compose logs -f panel

```



Consultar los registros del servidor central:



```bash

docker compose logs central

```



Visualizar el consumo de recursos:



```bash

docker stats

```



\### 8. Persistencia de datos



El sistema utiliza PostgreSQL para almacenar los eventos aceptados y rechazados. La base de datos se inicializa mediante el archivo `database/init.sql` y utiliza un volumen nombrado de Docker para conservar la información.



Para consultar el historial mediante el cliente administrativo:



```bash

docker compose run --rm admin python -m admin.cliente\_admin

```



En el menú, seleccionar la opción HISTORIAL e indicar la cantidad de registros solicitados.



\### 9. Escalabilidad y tolerancia a fallos



Se comprobó la capacidad de escalar las instancias de garita mediante Docker Compose:



```bash

docker compose up -d --scale garita=3

```



Para reducir el número de instancias:



```bash

docker compose up -d --scale garita=2

```



Las pruebas permitieron verificar la identificación de garitas activas e inactivas y la continuidad de los componentes restantes ante la desconexión de una instancia.



\### 10. Pruebas de funcionamiento (D5)



Se realizaron pruebas para verificar el comportamiento del sistema distribuido:



\- Despl

