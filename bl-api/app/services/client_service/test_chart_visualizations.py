#!/usr/bin/env python3
"""
🧪 TEST DE VISUALIZACIONES - Catálogo de Gráficos Farmamia
Genera datos dummy y HTML para probar todos los gráficos con ApexCharts
"""

from chart_catalog import CHART_CATALOG_FIXED, ChartType

# =================================================================
# GENERADORES ESPECÍFICOS POR GRÁFICO (Código JavaScript exacto)
# =================================================================

def generate_chart_js(chart_id: str, chart_config: dict) -> str:
    """Genera el código JavaScript específico para cada gráfico"""
    
    # ===============================================================
    # CATEGORÍA 1: DISPONIBILIDAD DE PRODUCTOS
    # ===============================================================
    if chart_id == "pie_disponibilidad_productos":
        return """
    // CATEGORIA 1: Disponibilidad de Productos
    new ApexCharts(document.querySelector("#pie_disponibilidad_productos"), {
        series: [65, 25, 10],
        chart: { type: 'pie', height: 400 },
        labels: ['Disponible', 'No Disponible', 'No Catalogado'],
        colors: ['#28a745', '#dc3545', '#6c757d'],
        legend: { position: 'bottom' },
        dataLabels: { enabled: true }
    }).render();"""
    
    elif chart_id == "bar_top_productos_solicitados":
        return """
    new ApexCharts(document.querySelector("#bar_top_productos_solicitados"), {
        series: [{
            name: 'Solicitudes',
            data: [156, 142, 128, 115, 98, 87, 76, 65, 54, 43]
        }],
        chart: { type: 'bar', height: 500 },
        plotOptions: { bar: { horizontal: true, distributed: false } },
        xaxis: {
            categories: ['Paracetamol 500mg', 'Ibuprofeno 400mg', 'Amoxicilina 500mg', 
                        'Omeprazol 20mg', 'Loratadina 10mg', 'Metformina 850mg',
                        'Atorvastatina 20mg', 'Losartán 50mg', 'Vitamina C', 'Aspirina 100mg'],
            title: { text: 'Número de Solicitudes' }
        },
        yaxis: { title: { text: 'Producto' } },
        colors: ['#00a651'],
        dataLabels: { enabled: true }
    }).render();"""
    
    # ===============================================================
    # CATEGORÍA 2: RESOLUCIÓN DE NECESIDADES
    # ===============================================================
    elif chart_id == "donut_resolucion_necesidades":
        return """
    // CATEGORIA 2: Resolución de Necesidades
    new ApexCharts(document.querySelector("#donut_resolucion_necesidades"), {
        series: [78, 18, 4],
        chart: { type: 'donut', height: 400 },
        labels: ['Resuelta', 'No Resuelta', 'Indeterminado'],
        colors: ['#28a745', '#dc3545', '#6c757d'],
        legend: { position: 'bottom' },
        plotOptions: { pie: { donut: { size: '50%' } } },
        dataLabels: { enabled: true }
    }).render();"""
    
    elif chart_id == "wordcloud_razones_no_resolucion":
        return """
    WordCloud(document.getElementById('wordcloud_razones_no_resolucion'), {
        list: [
            ['Producto agotado', 45],
            ['Precio elevado', 38],
            ['No hay genérico', 32],
            ['Receta requerida', 28],
            ['Horario de atención', 24],
            ['Sin stock', 22],
            ['Entrega demorada', 18],
            ['Información insuficiente', 15],
            ['Sistema caído', 12],
            ['Falta capacitación', 10]
        ],
        gridSize: 16,
        weightFactor: 3,
        fontFamily: 'Arial',
        color: function() {
            var colors = ['#dc3545', '#ffc107', '#fd7e14'];
            return colors[Math.floor(Math.random() * colors.length)];
        },
        rotateRatio: 0,
        backgroundColor: '#fafbfc'
    });"""
    
    # ===============================================================
    # CATEGORÍA 3: TIPO DE INTERACCIÓN
    # ===============================================================
    elif chart_id == "pie_tipo_interaccion":
        return """
    // CATEGORIA 3: Tipo de Interacción
    new ApexCharts(document.querySelector("#pie_tipo_interaccion"), {
        series: [42, 28, 20, 10],
        chart: { type: 'pie', height: 400 },
        labels: ['Venta Efectiva', 'Solo Consulta', 'Mixta', 'Venta Perdida'],
        colors: ['#28a745', '#17a2b8', '#ffc107', '#dc3545'],
        legend: { position: 'bottom' },
        dataLabels: { enabled: true }
    }).render();"""
    
    elif chart_id == "line_tasa_conversion_diaria":
        return """
    new ApexCharts(document.querySelector("#line_tasa_conversion_diaria"), {
        series: [{
            name: 'Tasa de Conversión',
            data: [65, 68, 72, 70, 75, 78, 76, 80, 82, 79, 83, 85, 84, 88, 87]
        }],
        chart: { type: 'line', height: 400, toolbar: { show: true } },
        stroke: { curve: 'smooth', width: 3 },
        markers: { size: 6 },
        xaxis: {
            categories: ['01/11', '02/11', '03/11', '04/11', '05/11', '06/11', '07/11',
                        '08/11', '09/11', '10/11', '11/11', '12/11', '13/11', '14/11', '15/11'],
            title: { text: 'Fecha' }
        },
        yaxis: {
            title: { text: 'Tasa de Conversión (%)' },
            max: 100
        },
        colors: ['#00a651']
    }).render();"""
    
    # ===============================================================
    # CATEGORÍA 4: VENTAS PERDIDAS
    # ===============================================================
    elif chart_id == "line_ventas_perdidas_tiempo":
        return """
    // CATEGORIA 4: Ventas Perdidas
    new ApexCharts(document.querySelector("#line_ventas_perdidas_tiempo"), {
        series: [{
            name: 'Ventas Perdidas',
            data: [12, 15, 10, 18, 14, 11, 16, 13, 17, 12, 15, 14, 19, 16, 14]
        }],
        chart: { type: 'line', height: 400, toolbar: { show: true } },
        stroke: { curve: 'smooth', width: 3 },
        markers: { size: 6 },
        xaxis: {
            categories: ['01/11', '02/11', '03/11', '04/11', '05/11', '06/11', '07/11',
                        '08/11', '09/11', '10/11', '11/11', '12/11', '13/11', '14/11', '15/11'],
            title: { text: 'Fecha' }
        },
        yaxis: { title: { text: 'Ventas Perdidas' } },
        colors: ['#dc3545']
    }).render();"""
    
    elif chart_id == "bar_top_productos_venta_perdida":
        return """
    new ApexCharts(document.querySelector("#bar_top_productos_venta_perdida"), {
        series: [{
            name: 'Ventas Perdidas',
            data: [45, 38, 32, 28, 24, 22, 18, 15, 12, 10, 8, 7, 6, 5, 4]
        }],
        chart: { type: 'bar', height: 550 },
        plotOptions: { bar: { horizontal: true } },
        xaxis: {
            categories: ['Insulina Glargina', 'Adalimumab', 'Pregabalina 150mg', 
                        'Rivaroxabán 20mg', 'Apixabán 5mg', 'Dapagliflozina',
                        'Empagliflozina', 'Sitagliptina', 'Canagliflozina',
                        'Linagliptina', 'Saxagliptina', 'Alogliptina',
                        'Liraglutida', 'Dulaglutida', 'Semaglutida'],
            title: { text: 'Cantidad de Ventas Perdidas' }
        },
        yaxis: { title: { text: 'Producto' } },
        colors: ['#dc3545'],
        dataLabels: { enabled: true }
    }).render();"""
    
    # ===============================================================
    # CATEGORÍA 5: CROSS-SELLING
    # ===============================================================
    elif chart_id == "donut_cross_selling":
        return """
    // CATEGORIA 5: Cross-Selling
    new ApexCharts(document.querySelector("#donut_cross_selling"), {
        series: [32, 68],
        chart: { type: 'donut', height: 400 },
        labels: ['Sí', 'No'],
        colors: ['#28a745', '#6c757d'],
        legend: { position: 'bottom' },
        plotOptions: { pie: { donut: { size: '50%' } } },
        dataLabels: { enabled: true }
    }).render();"""
    
    elif chart_id == "wordcloud_productos_cross_selling":
        return """
    WordCloud(document.getElementById('wordcloud_productos_cross_selling'), {
        list: [
            ['Vitaminas', 52],
            ['Protector solar', 45],
            ['Suplementos', 38],
            ['Pañales', 35],
            ['Cremas hidratantes', 32],
            ['Shampoo medicado', 28],
            ['Termómetro', 25],
            ['Mascarillas', 22],
            ['Alcohol gel', 20],
            ['Jeringas', 18]
        ],
        gridSize: 16,
        weightFactor: 3,
        fontFamily: 'Arial',
        color: function() {
            var colors = ['#00a651', '#0066cc', '#28a745', '#17a2b8'];
            return colors[Math.floor(Math.random() * colors.length)];
        },
        rotateRatio: 0,
        backgroundColor: '#fafbfc'
    });"""
    
    # ===============================================================
    # CATEGORÍA 6: PROMOCIONES Y OFERTAS
    # ===============================================================
    elif chart_id == "pie_iniciativa_promociones":
        return """
    // CATEGORIA 6: Promociones y Ofertas
    new ApexCharts(document.querySelector("#pie_iniciativa_promociones"), {
        series: [58, 35, 7],
        chart: { type: 'pie', height: 400 },
        labels: ['Proactiva', 'Reactiva', 'No Aplica'],
        colors: ['#00a651', '#0066cc', '#6c757d'],
        legend: { position: 'bottom' },
        dataLabels: { enabled: true }
    }).render();"""
    
    elif chart_id == "bar_tipo_promociones":
        return """
    new ApexCharts(document.querySelector("#bar_tipo_promociones"), {
        series: [{
            name: 'Frecuencia',
            data: [85, 72, 58, 43, 36, 28]
        }],
        chart: { type: 'bar', height: 450 },
        plotOptions: { bar: { horizontal: false } },
        xaxis: {
            categories: ['2x1', 'Descuento %', 'Promoción por volumen', 
                        'Regalo con compra', 'Puntos fidelidad', 'Cupón descuento'],
            title: { text: 'Tipo de Promoción' }
        },
        yaxis: { title: { text: 'Frecuencia' } },
        colors: ['#00a651'],
        dataLabels: { enabled: true }
    }).render();"""
    
    # ===============================================================
    # CATEGORÍA 7: SATISFACCIÓN DEL CLIENTE
    # ===============================================================
    elif chart_id == "donut_satisfaccion_cliente":
        return """
    // CATEGORIA 7: Satisfacción del Cliente
    new ApexCharts(document.querySelector("#donut_satisfaccion_cliente"), {
        series: [72, 20, 8],
        chart: { type: 'donut', height: 400 },
        labels: ['Positivo', 'Neutral', 'Negativo'],
        colors: ['#28a745', '#ffc107', '#dc3545'],
        legend: { position: 'bottom' },
        plotOptions: { pie: { donut: { size: '50%' } } },
        dataLabels: { enabled: true }
    }).render();"""
    
    elif chart_id == "wordcloud_keywords_satisfaccion":
        return """
    WordCloud(document.getElementById('wordcloud_keywords_satisfaccion'), {
        list: [
            ['Excelente servicio', 62],
            ['Muy amable', 58],
            ['Rápido', 52],
            ['Buena atención', 48],
            ['Bien atendido', 45],
            ['Muy profesional', 42],
            ['Recomendado', 38],
            ['Gracias', 35],
            ['Satisfecho', 32],
            ['Buena experiencia', 30],
            ['Eficiente', 28],
            ['Cordial', 25],
            ['Resolvieron mi problema', 22],
            ['Muy bien', 20],
            ['Perfecto', 18]
        ],
        gridSize: 16,
        weightFactor: 3,
        fontFamily: 'Arial',
        color: function() {
            var colors = ['#28a745', '#00a651', '#17a2b8'];
            return colors[Math.floor(Math.random() * colors.length)];
        },
        rotateRatio: 0,
        backgroundColor: '#fafbfc'
    });"""
    
    elif chart_id == "wordcloud_keywords_insatisfaccion":
        return """
    WordCloud(document.getElementById('wordcloud_keywords_insatisfaccion'), {
        list: [
            ['Caro', 55],
            ['Lento', 48],
            ['No disponible', 42],
            ['Mal servicio', 38],
            ['Demora', 35],
            ['Filas largas', 32],
            ['No atienden', 28],
            ['Mala atención', 25],
            ['Desorganizado', 22],
            ['Sistema caído', 18]
        ],
        gridSize: 16,
        weightFactor: 3,
        fontFamily: 'Arial',
        color: function() {
            var colors = ['#dc3545', '#ffc107', '#fd7e14'];
            return colors[Math.floor(Math.random() * colors.length)];
        },
        rotateRatio: 0,
        backgroundColor: '#fafbfc'
    });"""
    
    # ===============================================================
    # CATEGORÍA 8: QUEJAS Y RECLAMOS
    # ===============================================================
    elif chart_id == "bar_quejas_por_categoria":
        return """
    // CATEGORIA 8: Quejas y Reclamos
    new ApexCharts(document.querySelector("#bar_quejas_por_categoria"), {
        series: [{
            name: 'Cantidad',
            data: [45, 38, 32, 28, 22]
        }],
        chart: { type: 'bar', height: 450 },
        plotOptions: { bar: { horizontal: true } },
        xaxis: {
            categories: ['Precio', 'Tiempo de Espera', 'Servicio', 'Producto', 'Disponibilidad'],
            title: { text: 'Cantidad' }
        },
        yaxis: { title: { text: 'Categoría' } },
        colors: ['#dc3545'],
        dataLabels: { enabled: true }
    }).render();"""
    
    elif chart_id == "bar_stacked_severidad_quejas":
        return """
    new ApexCharts(document.querySelector("#bar_stacked_severidad_quejas"), {
        series: [
            { name: 'Leve', data: [15, 12, 10, 8, 6] },
            { name: 'Moderada', data: [18, 16, 14, 12, 10] },
            { name: 'Grave', data: [12, 10, 8, 8, 6] }
        ],
        chart: { type: 'bar', height: 450, stacked: true },
        plotOptions: { bar: { horizontal: true } },
        xaxis: {
            categories: ['Precio', 'Tiempo de Espera', 'Servicio', 'Producto', 'Disponibilidad'],
            title: { text: 'Cantidad' }
        },
        yaxis: { title: { text: 'Categoría' } },
        colors: ['#ffc107', '#fd7e14', '#dc3545'],
        legend: { position: 'top' },
        dataLabels: { enabled: true }
    }).render();"""
    
    # ===============================================================
    # CATEGORÍA 9: CUMPLIMIENTO DE PROTOCOLO
    # ===============================================================
    elif chart_id == "bar_cumplimiento_por_parametro":
        return """
    // CATEGORIA 9: Cumplimiento de Protocolo
    (function() {
        var data = [88, 92, 78, 85, 72, 65, 82, 90, 58, 88];
        var promedio = data.reduce((a, b) => a + b, 0) / data.length;
        var objetivo = 80;
        
        // Colores dinámicos según umbrales
        var colors = data.map(function(val) {
            if (val >= objetivo) return '#28a745';  // Verde: supera objetivo
            if (val >= 60) return '#ffc107';        // Amarillo: cerca del objetivo
            return '#dc3545';                        // Rojo: muy bajo
        });
        
        new ApexCharts(document.querySelector("#bar_cumplimiento_por_parametro"), {
            series: [{ 
                name: "Score Promedio", 
                data: data
            }],
            chart: { 
                type: 'bar', 
                height: 600,
                toolbar: { show: true }
            },
            plotOptions: { 
                bar: { 
                    horizontal: true,
                    distributed: true
                }
            },
            xaxis: { 
                categories: [
                    'Apertura Verbal Saludo', 
                    'Actitud Respetuosa', 
                    'Exploración y Confirmación Necesidad',
                    'Alternativas por Falta Stock',
                    'Beneficios y Promociones',
                    'Comunicación de Ahorro',
                    'Solicitud Identificación',
                    'Validación Productos y Entrega Cambio',
                    'Cross-Selling Complementario',
                    'Despedida Cierre'
                ],
                max: 100,
                tickAmount: 10,
                title: { text: 'Score Promedio (0-100)' }
            },
            yaxis: {
                title: { text: 'Parámetro' }
            },
            colors: colors,
            dataLabels: { 
                enabled: true, 
                formatter: function(val) { 
                    return val.toFixed(0) + '%'; 
                },
                style: {
                    fontSize: '12px',
                    fontWeight: 'bold',
                    colors: ['#fff']
                }
            },
            annotations: {
                xaxis: [
                    {
                        x: objetivo,
                        borderColor: '#00a651',
                        strokeDashArray: 4,
                        label: {
                            borderColor: '#00a651',
                            style: {
                                color: '#fff',
                                background: '#00a651',
                                fontSize: '12px',
                                fontWeight: 'bold'
                            },
                            text: 'Objetivo (80%)',
                            position: 'top',
                            offsetY: 0
                        }
                    },
                    {
                        x: promedio,
                        borderColor: '#6f42c1',
                        strokeDashArray: 2,
                        label: {
                            borderColor: '#6f42c1',
                            style: {
                                color: '#fff',
                                background: '#6f42c1',
                                fontSize: '12px',
                                fontWeight: 'bold'
                            },
                            text: 'Promedio (' + promedio.toFixed(1) + '%)',
                            position: 'bottom',
                            offsetY: 0
                        }
                    }
                ]
            },
            legend: {
                show: false
            },
            grid: {
                xaxis: {
                    lines: {
                        show: true
                    }
                }
            },
            tooltip: {
                y: {
                    formatter: function(val) {
                        var pct = val.toFixed(1) + '%';
                        var status = '';
                        if (val >= objetivo) {
                            status = ' ✓ Supera objetivo';
                        } else if (val >= 60) {
                            status = ' ⚠ Cerca del objetivo';
                        } else {
                            status = ' ✗ Por debajo del objetivo';
                        }
                        return pct + status;
                    }
                }
            },
            margin: { left: 250, right: 100, top: 60, bottom: 60 }
        }).render();
    })();"""
    
    else:
        return "    // Gráfico no implementado"

def generate_chart_html(chart_id: str, chart_config: dict) -> str:
    """Genera HTML completo para un gráfico (contenedor + script)"""
    js_code = generate_chart_js(chart_id, chart_config)
    
    # Determinar si necesita un canvas (para wordclouds)
    if chart_config["type"] == ChartType.WORDCLOUD:
        container = f'<canvas id="{chart_id}" width="600" height="400"></canvas>'
    else:
        container = f'<div id="{chart_id}"></div>'
    
    html = f"""
            <div class="chart-container">
                <h3>{chart_config['title']}</h3>
                <p class="description">{chart_config['description']}</p>
                {container}
            </div>"""
    
    return html

def generate_test_html():
    """Genera archivo HTML completo con todos los gráficos"""
    
    html_parts = ["""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Test de Visualizaciones - Farmamia</title>
    
    <!-- ApexCharts -->
    <script src="https://cdn.jsdelivr.net/npm/apexcharts"></script>
    
    <!-- WordCloud2 -->
    <script src="https://cdn.jsdelivr.net/npm/wordcloud@1.2.2/src/wordcloud2.min.js"></script>
    
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            background: #f5f7fa;
            margin: 0;
            padding: 20px;
        }
        
        .header {
            background: linear-gradient(135deg, #00a651 0%, #0066cc 100%);
            color: white;
            padding: 40px;
            border-radius: 12px;
            margin-bottom: 40px;
            text-align: center;
        }
        
        .header h1 {
            margin: 0;
            font-size: 2.5em;
        }
        
        .header p {
            margin: 10px 0 0 0;
            opacity: 0.9;
        }
        
        .category {
            background: white;
            border-radius: 12px;
            padding: 30px;
            margin-bottom: 40px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        
        .category-header {
            border-bottom: 3px solid #00a651;
            padding-bottom: 15px;
            margin-bottom: 30px;
        }
        
        .category-header h2 {
            color: #00a651;
            margin: 0;
            font-size: 1.8em;
        }
        
        .category-header .badge {
            background: #00a651;
            color: white;
            padding: 5px 12px;
            border-radius: 20px;
            font-size: 0.85em;
            margin-left: 10px;
        }
        
        .charts-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(500px, 1fr));
            gap: 30px;
        }
        
        .chart-container {
            background: #fafbfc;
            border: 1px solid #e1e4e8;
            border-radius: 8px;
            padding: 20px;
        }
        
        .chart-container h3 {
            color: #24292e;
            margin: 0 0 8px 0;
            font-size: 1.3em;
        }
        
        .chart-container .description {
            color: #586069;
            font-size: 0.9em;
            margin: 0 0 20px 0;
        }
        
        .stats {
            display: flex;
            gap: 20px;
            margin-bottom: 40px;
        }
        
        .stat-card {
            flex: 1;
            background: white;
            border-radius: 8px;
            padding: 20px;
            text-align: center;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        
        .stat-card .number {
            font-size: 2.5em;
            color: #00a651;
            font-weight: bold;
        }
        
        .stat-card .label {
            color: #586069;
            margin-top: 5px;
        }

        canvas {
            max-width: 100%;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>💊 Test de Visualizaciones</h1>
        <p>Catálogo de Gráficos - Farmamia</p>
    </div>
    
    <div class="stats">
        <div class="stat-card">
            <div class="number">9</div>
            <div class="label">Categorías</div>
        </div>
        <div class="stat-card">
            <div class="number">18</div>
            <div class="label">Gráficos</div>
        </div>
        <div class="stat-card">
            <div class="number">100%</div>
            <div class="label">Datos Dummy</div>
        </div>
    </div>
"""]
    
    # Mapeo de nombres de categorías
    category_names = {
        "product_availability": "📦 1. Disponibilidad de Productos",
        "need_resolution": "✅ 2. Resolución de Necesidades",
        "interaction_type": "💬 3. Tipo de Interacción",
        "lost_sales": "💰 4. Ventas Perdidas",
        "cross_selling": "🛒 5. Cross-Selling",
        "promotions": "🎁 6. Promociones y Ofertas",
        "customer_satisfaction": "😊 7. Satisfacción del Cliente",
        "complaints": "😠 8. Quejas y Reclamos",
        "protocol_compliance": "📋 9. Cumplimiento de Protocolo"
    }
    
    js_code_parts = []
    
    # Generar HTML de gráficos por categoría
    for cat_key, cat_data in CHART_CATALOG_FIXED.items():
        category_name = category_names.get(cat_key, cat_key)
        chart_count = len(cat_data["charts"])
        
        html_parts.append(f"""
    <!-- CATEGORÍA {cat_key.upper().replace('_', ' ')} -->
    <div class="category">
        <div class="category-header">
            <h2>{category_name} <span class="badge">{chart_count} gráficos</span></h2>
        </div>
        <div class="charts-grid">""")
        
        # Generar cada gráfico de la categoría
        for chart_id, chart_config in cat_data["charts"].items():
            html_parts.append(generate_chart_html(chart_id, chart_config))
            js_code_parts.append(generate_chart_js(chart_id, chart_config))
        
        html_parts.append("""
        </div>
    </div>
""")
    
    # Agregar sección de JavaScript
    html_parts.append("\n    <script>")
    html_parts.extend(js_code_parts)
    html_parts.append("""
        console.log('✅ Todas las visualizaciones de Farmamia renderizadas correctamente (18 gráficos)');
    </script>
</body>
</html>
""")
    
    return "".join(html_parts)

if __name__ == "__main__":
    print("Generando test de visualizaciones de Farmamia...")
    
    html_content = generate_test_html()
    
    output_file = "test_visualizaciones_farmamia_generado.html"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(html_content)
    
    print(f"OK - Archivo generado: {output_file}")
    print(f"Total de graficos: 18")
    print(f"Total de categorias: 9")
    print(f"\nAbre el archivo en tu navegador para ver los graficos")

