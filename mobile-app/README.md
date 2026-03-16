# VLLM-GraphQuery Mobile App

React Native mobile application with Expo for field operators to record and upload bodycam videos.

## Features

- **Video Recording**: Record videos using device camera with Expo Camera
- **GPS Tagging**: Automatically attach GPS coordinates to videos
- **Upload Progress**: Real-time upload progress tracking
- **Offline Support**: Queue videos for upload when connection is restored
- **Authentication**: JWT-based authentication with token refresh
- **Video History**: View uploaded videos with status indicators

## Tech Stack

- **React Native 0.73** - Mobile framework
- **Expo 50** - Development platform
- **TypeScript** - Type safety
- **React Navigation** - Navigation
- **Expo Camera** - Video recording
- **Expo Location** - GPS coordinates
- **Expo File System** - File handling
- **AsyncStorage** - Local storage
- **Axios** - HTTP client

## Prerequisites

- Node.js 18+
- Expo CLI: `npm install -g expo-cli`
- iOS Simulator (Mac) or Android Emulator
- Physical device for testing camera features

## Installation

```bash
# Install dependencies
npm install

# Start development server
npm start

# Run on iOS
npm run ios

# Run on Android
npm run android
```

## Configuration

The app connects to the backend API. Update the API URL in `src/services/api.ts`:

```typescript
const API_BASE_URL = __DEV__
  ? 'http://localhost:8000'  // Development
  : 'https://api.vllm-graphquery.com';  // Production
```

## Permissions

The app requires the following permissions:

- **Camera**: To record videos
- **Microphone**: To record audio
- **Location**: To attach GPS coordinates (optional but recommended)
- **Storage**: To save videos temporarily

Permissions are requested at runtime when needed.

## Project Structure

```
src/
├── components/       # Reusable components
│   ├── VideoRecorder.tsx
│   └── UploadProgress.tsx
├── contexts/         # React contexts
│   └── AuthContext.tsx
├── navigation/       # Navigation configuration
│   └── AppNavigator.tsx
├── screens/          # Screen components
│   ├── LoginScreen.tsx
│   ├── RecordScreen.tsx
│   └── HistoryScreen.tsx
├── services/         # API services
│   ├── api.ts
│   ├── auth.ts
│   └── upload.ts
├── types/            # TypeScript types
│   └── index.ts
└── utils/            # Utility functions
    └── storage.ts
```

## Usage

### For Field Operators

1. **Login**: Enter your credentials
2. **Record Video**: 
   - Tap the record button to start recording
   - Tap again to stop
   - GPS coordinates are automatically captured
3. **Upload**: Confirm upload after recording
4. **View History**: Check upload status and history

### Offline Support

If network is unavailable during upload:
- Videos are queued locally
- Automatic retry when connection is restored
- View pending uploads in history

## Building for Production

### iOS

```bash
# Build for iOS
expo build:ios

# Or use EAS Build
eas build --platform ios
```

### Android

```bash
# Build for Android
expo build:android

# Or use EAS Build
eas build --platform android
```

## Testing

```bash
# Run tests
npm test

# Run tests with coverage
npm test -- --coverage
```

## Troubleshooting

### Camera not working
- Ensure camera permissions are granted
- Test on physical device (camera doesn't work in simulator)

### Upload fails
- Check network connection
- Verify API URL is correct
- Check authentication token is valid

### GPS not working
- Enable location services on device
- Grant location permission to app
- Test outdoors for better GPS signal

## Environment Variables

Create a `.env` file:

```env
API_BASE_URL=http://localhost:8000
```

## License

Proprietary - VLLM-GraphQuery System

