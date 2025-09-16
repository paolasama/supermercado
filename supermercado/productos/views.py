from django.shortcuts import render
from django.db import models
from django.db.models import Sum, Count, Q, F
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.cache import cache_page
from .models import Producto
from ventas.models import Venta
import logging

# Configurar logging
logger = logging.getLogger(__name__)

@cache_page(60 * 5)  # Cache por 5 minutos
def dashboard(request):
    """
    Vista principal del dashboard que muestra estadísticas del supermercado.
    
    Incluye:
    - Total de ventas
    - Productos con stock crítico
    - Top productos por stock
    - Estadísticas adicionales
    """
    try:
        # Optimizar consultas con select_related y prefetch_related si es necesario
        
        # 1. Ventas totales con manejo de None
        ventas_data = Venta.objects.aggregate(
            total_cantidad=Sum('cantidad'),
            total_ventas=Count('id')
        )
        ventas_totales = ventas_data['total_cantidad'] or 0
        numero_ventas = ventas_data['total_ventas'] or 0
        
        # 2. Productos con stock crítico (mejorado)
        stock_critico = Producto.objects.filter(
            stock__lte=F('alerta_stock')
        ).select_related().order_by('stock')
        
        # 3. Top productos por stock
        top_productos = Producto.objects.all().order_by('-stock')[:5]
        
        # 4. Estadísticas adicionales
        productos_stats = Producto.objects.aggregate(
            total_productos=Count('id'),
            productos_sin_stock=Count('id', filter=Q(stock=0)),
            stock_total=Sum('stock')
        )
        
        # 5. Productos más vendidos (si tienes campo cantidad en Venta)
        try:
            productos_mas_vendidos = Venta.objects.values(
                'producto__nombre'
            ).annotate(
                total_vendido=Sum('cantidad')
            ).order_by('-total_vendido')[:5]
        except Exception as e:
            logger.warning(f"Error al obtener productos más vendidos: {e}")
            productos_mas_vendidos = []
        
        # 6. Alertas para el dashboard
        alertas = []
        if stock_critico.count() > 0:
            alertas.append({
                'tipo': 'warning',
                'mensaje': f'Hay {stock_critico.count()} productos con stock crítico'
            })
        
        if productos_stats['productos_sin_stock'] > 0:
            alertas.append({
                'tipo': 'danger',
                'mensaje': f'Hay {productos_stats["productos_sin_stock"]} productos sin stock'
            })
        
        context = {
            # Datos principales
            'ventas_totales': ventas_totales,
            'numero_ventas': numero_ventas,
            'stock_critico': stock_critico,
            'top_productos': top_productos,
            
            # Estadísticas adicionales
            'total_productos': productos_stats['total_productos'],
            'productos_sin_stock': productos_stats['productos_sin_stock'],
            'stock_total': productos_stats['stock_total'] or 0,
            'productos_mas_vendidos': productos_mas_vendidos,
            
            # Alertas y notificaciones
            'alertas': alertas,
            'tiene_stock_critico': stock_critico.exists(),
        }
        
        return render(request, 'dashboard.html', context)
        
    except Exception as e:
        logger.error(f"Error en dashboard: {e}")
        messages.error(request, "Error al cargar el dashboard. Intenta nuevamente.")
        
        # Contexto mínimo en caso de error
        context = {
            'ventas_totales': 0,
            'numero_ventas': 0,
            'stock_critico': [],
            'top_productos': [],
            'total_productos': 0,
            'productos_sin_stock': 0,
            'stock_total': 0,
            'productos_mas_vendidos': [],
            'alertas': [{
                'tipo': 'danger',
                'mensaje': 'Error al cargar los datos del dashboard'
            }],
            'tiene_stock_critico': False,
        }
        
        return render(request, 'dashboard.html', context)

def productos_list(request):
    """
    Vista para listar productos con paginación y filtros.
    """
    try:
        productos = Producto.objects.all().order_by('nombre')
        
        # Filtro por búsqueda
        search = request.GET.get('search')
        if search:
            productos = productos.filter(
                Q(nombre__icontains=search) |
                Q(descripcion__icontains=search)
            )
        
        # Filtro por stock crítico
        if request.GET.get('stock_critico'):
            productos = productos.filter(stock__lte=F('alerta_stock'))
        
        # Paginación
        paginator = Paginator(productos, 20)  # 20 productos por página
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        context = {
            'productos': page_obj,
            'search': search,
        }
        
        return render(request, 'productos_list.html', context)
        
    except Exception as e:
        logger.error(f"Error en productos_list: {e}")
        messages.error(request, "Error al cargar la lista de productos.")
        return render(request, 'productos_list.html', {'productos': []})

def dashboard_api(request):
    """
    API endpoint para obtener datos del dashboard en formato JSON.
    Útil para actualizaciones dinámicas con JavaScript.
    """
    try:
        ventas_totales = Venta.objects.aggregate(total=Sum('cantidad'))['total'] or 0
        stock_critico_count = Producto.objects.filter(
            stock__lte=F('alerta_stock')
        ).count()
        
        data = {
            'ventas_totales': ventas_totales,
            'stock_critico_count': stock_critico_count,
            'timestamp': timezone.now().isoformat(),
        }
        
        return JsonResponse(data)
        
    except Exception as e:
        logger.error(f"Error en dashboard_api: {e}")
        return JsonResponse({'error': 'Error al obtener datos'}, status=500)

