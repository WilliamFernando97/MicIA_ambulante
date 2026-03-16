# Mobile App Unit Tests

Unit tests for the VLLM-GraphQuery React Native mobile application.

## Test Structure

```
src/__tests__/
├── setup.ts                    # Test setup and configuration
├── screens/                    # Screen tests
│   ├── LoginScreen.test.tsx   # Login screen tests
│   ├── RecordScreen.test.tsx  # Record screen tests
│   └── HistoryScreen.test.tsx # History screen tests
├── components/                 # Component tests
│   ├── VideoRecorder.test.tsx # Video recorder tests
│   └── UploadProgress.test.tsx # Upload progress tests
├── services/                   # Service tests
│   ├── api.test.ts            # API client tests
│   ├── auth.test.ts           # Auth service tests
│   └── upload.test.ts         # Upload service tests
└── utils/                      # Utility tests
    └── storage.test.ts        # Storage utility tests
```

## Running Tests

### Prerequisites

Install dependencies:
```bash
cd mobile-app
npm install
```

### Run All Tests

```bash
# Run all tests
npm test

# Run tests in watch mode
npm test -- --watch

# Run tests with coverage
npm test -- --coverage

# Run specific test file
npm test -- src/__tests__/screens/LoginScreen.test.tsx
```

## Test Coverage

### Screens
**LoginScreen.test.tsx:**
- Renders login form
- Handles username/password input
- Submits login form
- Shows error messages
- Shows loading state
- Disables/enables submit button
- Handles network errors
- Clears error on input change

**RecordScreen.test.tsx:**
- Renders camera view
- Requests camera permissions
- Requests location permissions
- Shows permission denied message
- Starts/stops recording
- Shows recording duration
- Captures GPS coordinates
- Shows upload prompt
- Handles recording errors
- Disables controls during recording
- Flips camera

**HistoryScreen.test.tsx:**
- Renders video history list
- Loads videos on mount
- Shows empty state
- Handles loading errors
- Refreshes on pull-to-refresh
- Navigates to video details

### Components
**VideoRecorder.test.tsx:**
- Renders video recorder
- Shows record button
- Starts/stops recording
- Displays recording duration
- Calls onRecordingComplete
- Handles camera errors
- Shows camera controls
- Allows camera flip
- Disables controls during recording

**UploadProgress.test.tsx:**
- Renders progress bar
- Shows upload percentage
- Shows file name
- Shows upload status
- Handles upload completion
- Handles upload errors
- Shows cancel button
- Cancels upload

### Services
**api.test.ts:**
- Request interceptor (adds auth header)
- Response interceptor (handles 401)
- File upload with progress
- Error handling (400, 403, 500)
- Token management with AsyncStorage
- Offline support

**auth.test.ts:**
- Login successfully
- Logout successfully
- Store tokens in AsyncStorage
- Retrieve tokens from AsyncStorage
- Handle login errors
- Handle network errors

**upload.test.ts:**
- Upload video successfully
- Include GPS coordinates
- Track upload progress
- Handle upload errors
- Queue upload when offline
- Retrieve queued uploads
- Process queued uploads
- Remove from queue after success
- Keep in queue on failure
- Get upload status
- Validate file type
- Validate file size

### Utils
**storage.test.ts:**
- Store data in AsyncStorage
- Retrieve data from AsyncStorage
- Remove data from AsyncStorage
- Clear all data
- Handle JSON serialization
- Handle storage errors

## Test Patterns

### Mocking React Native Components

```typescript
jest.mock('react-native', () => ({
  ...jest.requireActual('react-native'),
  Platform: { OS: 'ios' },
}))
```

### Mocking Expo Modules

```typescript
jest.mock('expo-camera', () => ({
  Camera: {
    requestCameraPermissionsAsync: jest.fn(),
  },
}))
```

### Testing Screens

```typescript
import { render, fireEvent, waitFor } from '@testing-library/react-native'

const { getByPlaceholderText, getByText } = render(<LoginScreen />)

fireEvent.changeText(getByPlaceholderText('Usuario'), 'testuser')
fireEvent.press(getByText('Iniciar Sesión'))

await waitFor(() => {
  expect(authService.login).toHaveBeenCalled()
})
```

### Testing Async Operations

```typescript
await waitFor(() => {
  expect(getByText('Success')).toBeTruthy()
})
```

## Mocking Strategies

### AsyncStorage
```typescript
jest.mock('@react-native-async-storage/async-storage', () => ({
  setItem: jest.fn(),
  getItem: jest.fn(),
  removeItem: jest.fn(),
  clear: jest.fn(),
}))
```

### Expo Camera
```typescript
jest.mock('expo-camera', () => ({
  Camera: {
    requestCameraPermissionsAsync: jest.fn(() =>
      Promise.resolve({ status: 'granted' })
    ),
  },
}))
```

### Expo Location
```typescript
jest.mock('expo-location', () => ({
  requestForegroundPermissionsAsync: jest.fn(),
  getCurrentPositionAsync: jest.fn(() =>
    Promise.resolve({
      coords: { latitude: 40.7128, longitude: -74.006 },
    })
  ),
}))
```

### React Navigation
```typescript
jest.mock('@react-navigation/native', () => ({
  useNavigation: () => ({
    navigate: jest.fn(),
    goBack: jest.fn(),
  }),
}))
```

## Code Coverage Goals

- **Overall**: >80% coverage
- **Screens**: >75% coverage
- **Components**: >80% coverage
- **Services**: >85% coverage
- **Utils**: >90% coverage

## CI/CD Integration

Tests run automatically in CI/CD:

```yaml
# .github/workflows/test.yml
- name: Run Mobile App Tests
  run: |
    cd mobile-app
    npm install
    npm test -- --coverage
```

## Troubleshooting

### Tests Failing
- Clear cache: `npm test -- --clearCache`
- Reinstall dependencies: `rm -rf node_modules && npm install`
- Check mock implementations

### Permission Tests Failing
- Ensure Expo mocks are properly configured
- Check that permission requests return expected values

### Async Issues
- Use `waitFor` for async operations
- Ensure promises are awaited
- Check timeout values

## Notes

- All tests use Jest as test runner
- React Native Testing Library for component tests
- All Expo modules are mocked
- No real camera or location access
- AsyncStorage is mocked for all tests
- Tests are fast and isolated

