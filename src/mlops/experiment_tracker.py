import mlflow
import mlflow.pytorch
import logging
import torch

logger = logging.getLogger(__name__)

class QuantMLflowTracker:
    """
    Wraps PyTorch training loops to log metrics and register models in MLflow.
    """
    def __init__(self, experiment_name="QuantAI_Finance_Engine"):
        # Set the tracking URI (can be a local folder, MLflow server, or Databricks)
        mlflow.set_tracking_uri("http://localhost:5000") 
        mlflow.set_experiment(experiment_name)
        self.experiment_name = experiment_name
        
    def log_diffusion_training(self, model: torch.nn.Module, epochs: int, 
                               final_loss: float, pca_variance: float):
        """Logs the training run of the Yield Curve Diffusion Model."""
        with mlflow.start_run(run_name=f"Diffusion_Training_{epochs}ep"):
            
            # 1. Log Hyperparameters
            mlflow.log_param("model_type", "Latent_Diffusion_PCA3")
            mlflow.log_param("epochs", epochs)
            mlflow.log_param("pca_dim", 3)
            mlflow.log_param("n_steps", 200)
            mlflow.log_param("learning_rate", 1e-3)
            
            # 2. Log Metrics
            mlflow.log_metric("final_mse_loss", final_loss)
            mlflow.log_metric("pca_variance_explained", pca_variance)
            
            # 3. Log the PyTorch Model to the Model Registry
            # This allows you to version control the AI (e.g., v1, v2, v3)
            mlflow.pytorch.log_model(model, "diffusion_denoiser")
            
            logger.info(f"✅ Model logged to MLflow Registry: {self.experiment_name}/diffusion_denoiser")
            
    def log_nlp_quant_inference(self, news_text: str, sentiment_score: float, 
                                predicted_lambda: float, caplet_price: float):
        """Logs individual AI inference events for auditing and debugging."""
        with mlflow.start_run(run_name="NLP_Inference_Log", nested=True):
            mlflow.log_param("news_snippet", news_text[:100])
            mlflow.log_metric("sentiment_score", sentiment_score)
            mlflow.log_metric("predicted_jump_intensity", predicted_lambda)
            mlflow.log_metric("resulting_caplet_price", caplet_price)