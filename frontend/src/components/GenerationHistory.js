import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { ScrollArea } from './ui/scroll-area';
import { 
  History, 
  Download, 
  Eye, 
  Clock, 
  CheckCircle2, 
  XCircle, 
  Loader2,
  FileText,
  Image
} from 'lucide-react';

const GenerationHistory = ({ onViewDetails }) => {
  const [generations, setGenerations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchGenerations();
  }, []);

  const fetchGenerations = async () => {
    try {
      setLoading(true);
      const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
      const response = await fetch(`${API}/generations`);
      
      if (!response.ok) {
        throw new Error('Failed to fetch generations');
      }

      const data = await response.json();
      setGenerations(data);
      setError(null);
    } catch (error) {
      console.error('Failed to fetch generations:', error);
      setError(error.message);
    } finally {
      setLoading(false);
    }
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'pending':
        return <Clock className="h-4 w-4 text-yellow-500" />;
      case 'processing':
        return <Loader2 className="h-4 w-4 text-blue-500 animate-spin" />;
      case 'completed':
        return <CheckCircle2 className="h-4 w-4 text-green-500" />;
      case 'failed':
        return <XCircle className="h-4 w-4 text-red-500" />;
      default:
        return <Clock className="h-4 w-4 text-gray-500" />;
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

  const downloadFile = async (jobId, filename) => {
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
    }
  };

  if (loading) {
    return (
      <Card className="w-full max-w-4xl mx-auto">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <History className="h-5 w-5" />
            Generation History
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-8 w-8 animate-spin text-blue-500 mr-3" />
            <span>Loading history...</span>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (error) {
    return (
      <Card className="w-full max-w-4xl mx-auto">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <History className="h-5 w-5" />
            Generation History
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-center py-8">
            <XCircle className="h-12 w-12 text-red-500 mx-auto mb-4" />
            <p className="text-red-600 mb-4">Error loading history: {error}</p>
            <Button onClick={fetchGenerations} variant="outline">
              Try Again
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="w-full max-w-4xl mx-auto">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <History className="h-5 w-5" />
          Generation History
        </CardTitle>
        <CardDescription>
          View and download your previously generated 3D models
        </CardDescription>
      </CardHeader>
      <CardContent>
        {generations.length === 0 ? (
          <div className="text-center py-8">
            <FileText className="h-12 w-12 text-gray-400 mx-auto mb-4" />
            <p className="text-gray-500">No 3D models generated yet</p>
            <p className="text-sm text-gray-400 mt-2">
              Upload a house photo to create your first 3D model
            </p>
          </div>
        ) : (
          <ScrollArea className="h-96">
            <div className="space-y-4">
              {generations.map((generation) => (
                <div
                  key={generation.id}
                  className="flex items-center justify-between p-4 border rounded-lg hover:bg-gray-50"
                >
                  <div className="flex items-center gap-4">
                    <div className="flex-shrink-0">
                      <Image className="h-10 w-10 text-gray-400" />
                    </div>
                    <div className="flex-grow">
                      <div className="flex items-center gap-2 mb-1">
                        <h4 className="font-medium">{generation.model_name}</h4>
                        <Badge className={getStatusColor(generation.status)}>
                          {generation.status}
                        </Badge>
                      </div>
                      <p className="text-sm text-gray-600 mb-1">
                        File: {generation.filename}
                      </p>
                      <p className="text-xs text-gray-500">
                        Created: {new Date(generation.created_at).toLocaleString()}
                      </p>
                      {generation.completed_at && (
                        <p className="text-xs text-gray-500">
                          Completed: {new Date(generation.completed_at).toLocaleString()}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {getStatusIcon(generation.status)}
                    
                    {generation.status === 'processing' && generation.progress && (
                      <span className="text-sm text-blue-600">
                        {generation.progress}%
                      </span>
                    )}

                    {generation.status === 'completed' && generation.output_files && (
                      <div className="flex items-center gap-1">
                        {generation.output_files.slice(0, 2).map((file, index) => (
                          <Button
                            key={index}
                            size="sm"
                            variant="outline"
                            onClick={() => downloadFile(
                              generation.id,
                              file.path.split('/').pop()
                            )}
                            className="h-8 px-2"
                          >
                            <Download className="h-3 w-3 mr-1" />
                            {file.format.toUpperCase()}
                          </Button>
                        ))}
                        {generation.output_files.length > 2 && (
                          <span className="text-xs text-gray-500 ml-1">
                            +{generation.output_files.length - 2} more
                          </span>
                        )}
                      </div>
                    )}

                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => onViewDetails && onViewDetails(generation.id)}
                    >
                      <Eye className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </ScrollArea>
        )}
        
        <div className="mt-4 flex justify-center">
          <Button onClick={fetchGenerations} variant="outline" size="sm">
            Refresh
          </Button>
        </div>
      </CardContent>
    </Card>
  );
};

export default GenerationHistory;