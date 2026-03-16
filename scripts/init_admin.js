// Script para crear/actualizar usuario admin
db = db.getSiblingDB('development');

// Eliminar usuario existente si hay
db.users.deleteOne({ username: 'admin' });

// Crear nuevo usuario admin
// Password: admin123 (hasheado con bcrypt)
db.users.insertOne({
  username: 'admin',
  email: 'admin@micia.local',
  password: '$2b$12$fbvBCKPgVo8PMntdFt8/a.FdvlJF9hOtQ1Qj2ijyYvs9KHrSKl1Xi',
  role: 'admin',
  is_active: true,
  created_at: new Date(),
  updated_at: new Date()
});

print('Usuario admin creado:');
print('  Username: admin');
print('  Password: admin123');
printjson(db.users.findOne({ username: 'admin' }));
