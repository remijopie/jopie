import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Progress } from './ui/progress';
import { Badge } from './ui/badge';
import { Alert, AlertDescription } from './ui/alert';
import { 
  Download, 
  Clock, 
  CheckCircle2, 
  XCircle, 
  Loader2, 
  FileText,
  RefreshCw 
} from 'lucide-react';

const ModelStatus = ({ jobId, onComplete, onError }) => {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [polling, setPolling] = useState(true);

  useEffect(() => {
    if (!jobId || !polling) return;

    const pollStatus = async () => {
      try {
        const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
        const response = await fetch(`${API}/generation-status/${jobId}`);
        
        if (!response.ok) {
          throw new Error('Failed to fetch status');
        }

        const data = await response.json();
        setStatus(data);
        setLoading(false);

        // Stop polling when job is complete or failed
        if (data.status === 'completed' || data.status === 'failed') {
          setPolling(false);
          if (data.status === 'completed') {
            onComplete && onComplete(data);
          } else {
            onError && onError(data.error_message);
          }
        }
      } catch (error) {
        console.error('Status polling error:', error);
        setLoading(false);
        onError && onError(error.message);
      }
    };

    // Initial fetch
    pollStatus();

    // Set up polling interval
    const interval = setInterval(pollStatus, 3000); // Poll every 3 seconds

    return () => clearInterval(interval);
  }, [jobId, polling, onComplete, onError]);

  const getStatusIcon = (status) => {
    switch (status) {
      case 'pending':
        return <Clock className="h-5 w-5 text-yellow-500" />;
      case 'processing':
        return <Loader2 className="h-5 w-5 text-blue-500 animate-spin" />;
      case 'completed':
        return <CheckCircle2 className="h-5 w-5 text-green-500" />;
      case 'failed':
        return <XCircle className="h-5 w-5 text-red-500" />;
      default:
        return <Clock className="h-5 w-5 text-gray-500" />;
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'pending':
        return 'bg-yellow-100 text-yellow-800';
      case 'processing':
        return 'bg-blue-100 text-blue-800';
      case 'completed':
        return 'bg-green-100 text-green-800';
      case 'failed':
        return 'bg-red-100 text-red-800';
      default:
        return 'bg-gray-100 text-gray-800';
    }
  };

  const getStatusMessage = (status) => {
    switch (status) {
      case 'pending':
        return 'Your photo is in the processing queue. This usually takes a few moments.';
      case 'processing':
        return 'Converting your photo to 3D model. This may take several minutes.';
      case 'completed':
        return 'Your 3D model has been generated successfully! Download the files below.';
      case 'failed':
        return 'Something went wrong during the conversion process.';
      default:
        return 'Checking status...';
    }
  };

  const downloadFile = async (filename, format) => {
    try {
      const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
      const response = await fetch(`${API}/download/${jobId}/${filename}`);
      
      if (!response.ok) {
        throw new Error('Download failed');
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.style.display = 'none';
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (error) {
      console.error('Download error:', error);
      onError && onError('Download failed');
    }
  };

  const getFileIcon = (format) => {
    return <FileText className="h-4 w-4" />;
  };

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const restartPolling = () => {
    setLoading(true);
    setPolling(true);
  };

  if (loading && !status) {
    return (
      <Card className="w-full max-w-2xl mx-auto">
        <CardContent className="pt-6">
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-8 w-8 animate-spin text-blue-500 mr-3" />
            <span>Loading status...</span>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="w-full max-w-2xl mx-auto">
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            {getStatusIcon(status?.status)}
            3D Model Generation
          </div>
          <Badge className={getStatusColor(status?.status)}>
            {status?.status?.toUpperCase() || 'UNKNOWN'}
          </Badge>
        </CardTitle>
        <CardDescription>
          Model: {status?.model_name || 'Unknown'}
          {status?.created_at && (
            <span className="block text-xs text-gray-500 mt-1">
              Started: {new Date(status.created_at).toLocaleString()}
            </span>
          )}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <Alert>
          <AlertDescription>
            {getStatusMessage(status?.status)}
          </AlertDescription>
        </Alert>

        {status?.status === 'processing' && (
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium">Progress</span>
              <span className="text-sm text-gray-500">{status.progress || 0}%</span>
            </div>
            <Progress value={status.progress || 0} className="w-full" />
          </div>
        )}

        {status?.status === 'failed' && status?.error_message && (
          <Alert variant="destructive">
            <XCircle className="h-4 w-4" />
            <AlertDescription>
              Error: {status.error_message}
            </AlertDescription>
          </Alert>
        )}

        {status?.status === 'completed' && status?.output_files && (
          <div className="space-y-3">
            <h4 className="font-medium text-sm">Available Downloads:</h4>
            <div className="grid gap-2">
              {status.output_files.map((file, index) => (
                <div 
                  key={index}
                  className="flex items-center justify-between p-3 border rounded-lg hover:bg-gray-50"
                >
                  <div className="flex items-center gap-3">
                    {getFileIcon(file.format)}
                    <div>
                      <p className="font-medium text-sm">
                        {file.format.toUpperCase()} Format
                      </p>
                      <p className="text-xs text-gray-500">
                        {formatFileSize(file.size)}
                      </p>
                    </div>
                  </div>
                  <Button
                    size="sm"
                    onClick={() => downloadFile(
                      file.path.split('/').pop(),
                      file.format
                    )}
                  >
                    <Download className="h-4 w-4 mr-1" />
                    Download
                  </Button>
                </div>
              ))}
            </div>
          </div>
        )}

        {(status?.status === 'failed' || !polling) && (
          <div className="flex justify-center">
            <Button 
              variant="outline" 
              onClick={restartPolling}
              className="flex items-center gap-2"
            >
              <RefreshCw className="h-4 w-4" />
              Refresh Status
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
};

export default ModelStatus;