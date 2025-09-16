from django.db import models
from productos.models import Producto

class Venta(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.PositiveIntegerField()
    fecha = models.DateTimeField(auto_now_add=True)

    def total(self):
        return self.cantidad * self.producto.precio
