# 📱 Guía de Compilación e Instalación del APK

Esta guía explica cómo compilar e instalar la aplicación MicIA Multimodal en un dispositivo Android.

---

## 📋 Requisitos Previos

### En tu computadora:

- **Node.js 18+** instalado ([descargar](https://nodejs.org/))
- **Expo CLI** instalado: `npm install -g expo-cli`
- **EAS CLI** instalado: `npm install -g eas-cli`
- **Android Studio** (opcional, solo si quieres usar emulador)
- Cable USB para conectar el teléfono

### En el dispositivo Android:

- **Android 7.0 (API 24)** o superior
- **Espacio disponible**: ~50 MB
- **Configuración habilitada**: "Instalar aplicaciones de origen desconocido"

---

## 🔨 OPCIÓN 1: Compilar APK con EAS Build (Recomendado)

### 1. Preparar el proyecto

```bash
cd micia_multimodal/mobile-app

# Instalar dependencias
npm install

# Iniciar sesión en Expo
expo login
```

### 2. Configurar EAS Build

```bash
# Inicializar EAS
eas build:configure
```

Esto creará un archivo `eas.json`. Edítalo para configurar el build:

```json
{
  "build": {
    "preview": {
      "android": {
        "buildType": "apk",
        "gradleCommand": ":app:assembleRelease"
      }
    },
    "production": {
      "android": {
        "buildType": "app-bundle"
      }
    }
  }
}
```

### 3. Actualizar `app.json`

Asegúrate de que `app.json` tenga la configuración correcta:

```json
{
  "expo": {
    "name": "MicIA Multimodal",
    "slug": "micia-multimodal",
    "version": "1.0.0",
    "android": {
      "package": "com.farmamia.micia",
      "versionCode": 1,
      "permissions": [
        "CAMERA",
        "RECORD_AUDIO",
        "ACCESS_FINE_LOCATION",
        "READ_EXTERNAL_STORAGE",
        "WRITE_EXTERNAL_STORAGE"
      ],
      "adaptiveIcon": {
        "foregroundImage": "./assets/icon.png",
        "backgroundColor": "#ffffff"
      }
    }
  }
}
```

### 4. Compilar APK

```bash
# Compilar APK de desarrollo/preview
eas build --platform android --profile preview

# Espera aproximadamente 10-15 minutos
# EAS te dará un link para descargar el APK cuando termine
```

### 5. Descargar APK

Una vez que el build termine, EAS te dará un enlace. Descarga el APK a tu computadora.

---

## 🔨 OPCIÓN 2: Compilar APK Localmente (Sin EAS)

### 1. Preparar el proyecto

```bash
cd micia_multimodal/mobile-app

# Instalar dependencias
npm install

# Eject del proyecto (esto crea carpetas android/ e ios/)
expo eject
```

### 2. Instalar Android SDK

Si no tienes Android Studio, descarga el SDK:

```bash
# Windows (con Chocolatey)
choco install android-sdk

# Mac (con Homebrew)
brew install --cask android-sdk

# Linux
sudo apt install android-sdk
```

Configura las variables de entorno:

```bash
# Windows (agregar al PATH)
ANDROID_HOME=C:\Users\TuUsuario\AppData\Local\Android\Sdk
PATH=%PATH%;%ANDROID_HOME%\platform-tools;%ANDROID_HOME%\tools

# Linux/Mac (agregar a ~/.bashrc o ~/.zshrc)
export ANDROID_HOME=$HOME/Android/Sdk
export PATH=$PATH:$ANDROID_HOME/platform-tools
export PATH=$PATH:$ANDROID_HOME/tools
```

### 3. Compilar APK

```bash
cd android

# Compilar APK de release
./gradlew assembleRelease

# El APK estará en:
# android/app/build/outputs/apk/release/app-release.apk
```

---

## 📲 Instalación en el Dispositivo

### Método 1: Vía Cable USB

#### En Windows:

1. Conecta el teléfono al PC con cable USB
2. Habilita "Depuración USB" en el teléfono:
   - Ve a **Ajustes → Acerca del teléfono**
   - Toca **7 veces** en "Número de compilación"
   - Ve a **Ajustes → Opciones de desarrollador**
   - Activa **Depuración USB**

3. Instala el APK:

```bash
# Verificar que el dispositivo esté conectado
adb devices

# Instalar APK
adb install micia-multimodal.apk

# O si descargaste con EAS:
adb install path/to/downloaded.apk
```

#### En Mac/Linux:

```bash
# Instalar adb si no lo tienes
brew install android-platform-tools  # Mac
sudo apt install adb                  # Linux

# Verificar dispositivo
adb devices

# Instalar
adb install micia-multimodal.apk
```

### Método 2: Vía Transferencia de Archivo

1. Copia el archivo APK al teléfono:
   - Conéctalo por USB y copia el APK a la carpeta "Descargas"
   - O envíalo por email/WhatsApp/Google Drive

2. En el teléfono:
   - Ve a **Ajustes → Seguridad**
   - Activa **Orígenes desconocidos** o **Instalar apps desconocidas**
   - Abre la app "Archivos" o "Mis archivos"
   - Busca el APK y tócalo
   - Toca **Instalar**

### Método 3: Vía Expo Go (Para desarrollo)

Si solo quieres probar la app sin compilar:

1. Instala **Expo Go** desde Google Play Store
2. En tu computadora:

```bash
cd micia_multimodal/mobile-app
expo start
```

3. Escanea el código QR que aparece con la app Expo Go

---

## ⚙️ Configuración Inicial de la APK

### Primera vez que abres la app:

1. **Permitir permisos**:
   - Cámara
   - Micrófono
   - Ubicación (solo para modo bodycam)
   - Almacenamiento

2. **Configurar el servidor**:
   - Ve a **Ajustes**
   - Ingresa la URL del BL-API: `http://TU_IP:8000`
   - Si estás en la misma red que el servidor: `http://192.168.1.X:8000`
   - Si usas ngrok u otro túnel: `https://tu-url.ngrok.io`

3. **Seleccionar modo**:
   - **Counter Station**: Para farmacia (caja fija)
   - **Bodycam**: Para grabación móvil

4. **Configurar ubicación** (solo Counter Station):
   - Ingresa un ID de ubicación: `farmacia_centro_caja3`

---

## 🔧 Troubleshooting

### Error: "App not installed"

- Desinstala versiones anteriores de la app
- Verifica que el APK no esté corrupto (descárgalo de nuevo)
- Limpia el caché: `adb shell pm clear com.farmamia.micia`

### Error: "Parse Error"

- El APK está dañado o no es compatible con tu versión de Android
- Verifica que tu Android sea 7.0 o superior

### La app se cierra inmediatamente

- Verifica los logs:

```bash
adb logcat | grep MicIA
```

- Revisa que todos los permisos estén otorgados

### No puede conectarse al servidor

- Verifica que la URL sea correcta
- Asegúrate de estar en la misma red WiFi
- Prueba con `http://` en lugar de `https://`
- Verifica que el firewall no bloquee el puerto 8000

### Problemas de grabación de video/audio

- Verifica permisos en: **Ajustes → Apps → MicIA → Permisos**
- Reinicia la app
- Libera espacio en el dispositivo

---

## 📦 Generar APK Firmado para Producción

Si vas a publicar en Google Play Store:

### 1. Generar keystore

```bash
keytool -genkey -v -keystore micia-release.keystore -alias micia -keyalg RSA -keysize 2048 -validity 10000
```

### 2. Configurar gradle

Edita `android/gradle.properties`:

```properties
MICIA_RELEASE_STORE_FILE=micia-release.keystore
MICIA_RELEASE_KEY_ALIAS=micia
MICIA_RELEASE_STORE_PASSWORD=tu_password_store
MICIA_RELEASE_KEY_PASSWORD=tu_password_key
```

### 3. Compilar APK firmado

```bash
cd android
./gradlew assembleRelease
```

El APK estará en: `android/app/build/outputs/apk/release/app-release.apk`

---

## 🔄 Actualizar la APK

Para actualizar la app en dispositivos ya instalados:

1. Incrementa `versionCode` y `version` en `app.json`:

```json
{
  "expo": {
    "version": "1.1.0",
    "android": {
      "versionCode": 2
    }
  }
}
```

2. Compila el nuevo APK
3. Instala sobre la versión anterior:

```bash
adb install -r micia-multimodal-v1.1.0.apk
```

---

## 📚 Recursos Adicionales

- [Expo Build Documentation](https://docs.expo.dev/build/introduction/)
- [React Native Android Setup](https://reactnative.dev/docs/environment-setup)
- [Android Debug Bridge (adb)](https://developer.android.com/studio/command-line/adb)

---

## 🆘 Soporte

Si tienes problemas, revisa los logs:

```bash
# Logs del dispositivo
adb logcat -s ReactNativeJS:V

# Logs de Expo
expo start --dev-client
```

O consulta el archivo `docs/TROUBLESHOOTING_FUSION.md` para más ayuda.

