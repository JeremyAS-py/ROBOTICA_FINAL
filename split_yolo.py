from ultralytics import YOLO

def main():
    model = YOLO("yolov8n.pt")  

    model.train(
        data=r"C:\Users\Jeremy\Documents\CICLO 2025-2\robotica\DETECTOR DE ARANDANOS.v2-arandano_final1.yolov8\data.yaml",
        epochs=50,
        imgsz=512,      
        batch=8,        
        device=0,
        workers=0,     
        mosaic=0,
        mixup=0,
        cache=False,
        
        # ====== OPTIMIZACIONES ======
        lr0=0.0025,    
        patience=10,    
        optimizer="Adam" 
    )


    print("✅ Entrenamiento completado.")

if __name__ == "__main__":
    main()
