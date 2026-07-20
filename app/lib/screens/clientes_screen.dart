import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

class ClientesScreen extends StatefulWidget {
  const ClientesScreen({super.key});

  @override
  State<ClientesScreen> createState() => _ClientesScreenState();
}

class _ClientesScreenState extends State<ClientesScreen> {
  late Future<List<Map<String, dynamic>>> _future;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<List<Map<String, dynamic>>> _load() async {
    final rows = await Supabase.instance.client
        .from('clientes')
        .select()
        .order('created_at', ascending: false)
        .limit(100);
    return List<Map<String, dynamic>>.from(rows as List);
  }

  @override
  Widget build(BuildContext context) {
    final fmt = DateFormat('dd/MM/yyyy HH:mm');
    return Scaffold(
      appBar: AppBar(
        title: const Text('Clientes'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => setState(() => _future = _load()),
          ),
        ],
      ),
      body: FutureBuilder(
        future: _future,
        builder: (context, snap) {
          if (snap.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError) {
            return Center(child: Text('Error: ${snap.error}'));
          }
          final items = snap.data ?? [];
          if (items.isEmpty) {
            return const Center(child: Text('Sin clientes aún'));
          }
          return ListView.separated(
            itemCount: items.length,
            separatorBuilder: (_, __) => const Divider(height: 1),
            itemBuilder: (context, i) {
              final c = items[i];
              final potencial = c['es_cliente_potencial'] == true;
              return ListTile(
                leading: Icon(
                  potencial ? Icons.person : Icons.person_off_outlined,
                  color: potencial ? Colors.green : Colors.grey,
                ),
                title: Text(c['telefono']?.toString() ?? ''),
                subtitle: Text(
                  [
                    if (c['tipo_trabajo'] != null) c['tipo_trabajo'],
                    if (c['ubicacion'] != null) c['ubicacion'],
                    if (c['urgencia'] != null) 'Urgencia: ${c['urgencia']}',
                    if (c['created_at'] != null)
                      fmt.format(DateTime.tryParse(c['created_at'].toString())?.toLocal() ?? DateTime.now()),
                  ].join(' · '),
                ),
                isThreeLine: true,
              );
            },
          );
        },
      ),
    );
  }
}
