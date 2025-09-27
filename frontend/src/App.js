import React, { useState } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import PhotoUpload from "./components/PhotoUpload";
import ModelStatus from "./components/ModelStatus";
import GenerationHistory from "./components/GenerationHistory";
import { Toaster } from "./components/ui/toaster";
import { useToast } from "./hooks/use-toast";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./components/ui/tabs";
import { Button } from "./components/ui/button";
import { Home as HomeIcon, Upload, History, Settings } from "lucide-react";

const Home = () => {
  const [currentJob, setCurrentJob] = useState(null);
  const [activeTab, setActiveTab] = useState("upload");
  const { toast } = useToast();

  const handleUploadSuccess = (data) => {
    setCurrentJob(data.id);
    setActiveTab("status");
    toast({
      title: "Upload Successful",
      description: "Your photo has been uploaded and 3D model generation has started.",
      variant: "default",
    });
  };

  const handleUploadError = (error) => {
    toast({
      title: "Upload Failed",
      description: error,
      variant: "destructive",
    });
  };

  const handleGenerationComplete = (data) => {
    toast({
      title: "3D Model Ready!",
      description: "Your 3D model has been generated successfully. You can now download it.",
      variant: "default",
    });
  };

  const handleGenerationError = (error) => {
    toast({
      title: "Generation Failed",
      description: error,
      variant: "destructive",
    });
  };

  const handleViewDetails = (jobId) => {
    setCurrentJob(jobId);
    setActiveTab("status");
  };

  const startNewGeneration = () => {
    setCurrentJob(null);
    setActiveTab("upload");
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
      {/* Header */}
      <header className="bg-white shadow-sm border-b">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center py-4">
            <div className="flex items-center gap-3">
              <div className="bg-blue-600 p-2 rounded-lg">
                <HomeIcon className="h-6 w-6 text-white" />
              </div>
              <div>
                <h1 className="text-2xl font-bold text-gray-900">
                  Photo to 3D House
                </h1>
                <p className="text-sm text-gray-600">
                  Convert house photos into downloadable 3D models
                </p>
              </div>
            </div>
            <Button 
              onClick={startNewGeneration}
              className="flex items-center gap-2"
            >
              <Upload className="h-4 w-4" />
              New Generation
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
          <TabsList className="grid w-full max-w-md mx-auto grid-cols-3 mb-8">
            <TabsTrigger value="upload" className="flex items-center gap-2">
              <Upload className="h-4 w-4" />
              Upload
            </TabsTrigger>
            <TabsTrigger value="status" disabled={!currentJob} className="flex items-center gap-2">
              <Settings className="h-4 w-4" />
              Status
            </TabsTrigger>
            <TabsTrigger value="history" className="flex items-center gap-2">
              <History className="h-4 w-4" />
              History
            </TabsTrigger>
          </TabsList>

          <TabsContent value="upload" className="space-y-6">
            <div className="text-center mb-8">
              <h2 className="text-3xl font-bold text-gray-900 mb-4">
                Transform Your House Photos into 3D Models
              </h2>
              <p className="text-lg text-gray-600 max-w-2xl mx-auto">
                Upload a photo of any house and our AI will generate a downloadable 3D model 
                that you can use in Blender, Unity, or any 3D software.
              </p>
            </div>
            
            <PhotoUpload 
              onUploadSuccess={handleUploadSuccess}
              onUploadError={handleUploadError}
            />

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-12">
              <div className="text-center p-6 bg-white rounded-lg shadow-sm">
                <Upload className="h-12 w-12 text-blue-500 mx-auto mb-4" />
                <h3 className="font-semibold text-lg mb-2">1. Upload Photo</h3>
                <p className="text-gray-600">
                  Select a clear photo of a house from any angle
                </p>
              </div>
              <div className="text-center p-6 bg-white rounded-lg shadow-sm">
                <Settings className="h-12 w-12 text-blue-500 mx-auto mb-4" />
                <h3 className="font-semibold text-lg mb-2">2. AI Processing</h3>
                <p className="text-gray-600">
                  Our AI analyzes the image and creates a 3D model
                </p>
              </div>
              <div className="text-center p-6 bg-white rounded-lg shadow-sm">
                <HomeIcon className="h-12 w-12 text-blue-500 mx-auto mb-4" />
                <h3 className="font-semibold text-lg mb-2">3. Download Model</h3>
                <p className="text-gray-600">
                  Get your 3D model in multiple formats (OBJ, PLY, STL)
                </p>
              </div>
            </div>
          </TabsContent>

          <TabsContent value="status" className="space-y-6">
            {currentJob ? (
              <ModelStatus 
                jobId={currentJob}
                onComplete={handleGenerationComplete}
                onError={handleGenerationError}
              />
            ) : (
              <div className="text-center py-12">
                <Settings className="h-16 w-16 text-gray-400 mx-auto mb-4" />
                <h3 className="text-xl font-semibold text-gray-700 mb-2">
                  No Active Generation
                </h3>
                <p className="text-gray-500 mb-6">
                  Upload a photo to start generating a 3D model
                </p>
                <Button onClick={() => setActiveTab("upload")}>
                  Upload Photo
                </Button>
              </div>
            )}
          </TabsContent>

          <TabsContent value="history" className="space-y-6">
            <GenerationHistory onViewDetails={handleViewDetails} />
          </TabsContent>
        </Tabs>
      </main>

      {/* Footer */}
      <footer className="bg-white border-t mt-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="text-center text-gray-600">
            <p>Powered by AI and Open3D • Convert house photos to 3D models</p>
            <p className="text-sm mt-2">
              Supported formats: OBJ, PLY, STL • Compatible with Blender, Unity, and more
            </p>
          </div>
        </div>
      </footer>

      <Toaster />
    </div>
  );
};

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Home />}>
            <Route index element={<Home />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;
