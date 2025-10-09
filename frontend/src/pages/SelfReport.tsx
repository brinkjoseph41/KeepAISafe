import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { SelfReportForm } from '@/components/forms/SelfReportForm';
import { submitSelfReport, SelfReportData } from '@/services/selfReportService';
import { useToast } from '@/hooks/use-toast';
import { Button } from '@/components/ui/button';
import { ArrowLeft } from 'lucide-react';

const SelfReport = () => {
    const [isSubmitting, setIsSubmitting] = useState(false);
    const { toast } = useToast();

    const handleFormSubmit = async (data: SelfReportData) => {
        setIsSubmitting(true);

        try {
            const submission = await submitSelfReport(data);

            // Show success toast
            toast({
                title: "Report Submitted Successfully",
                description: `Your report (ID: ${submission.id.slice(-8)}) has been submitted and is pending review.`,
                duration: 5000,
            });

            console.log('Self-report submitted successfully:', submission);
        } catch (error) {
            // Show error toast
            toast({
                title: "Submission Failed",
                description: "There was an error submitting your report. Please try again.",
                variant: "destructive",
                duration: 5000,
            });

            console.error('Failed to submit self-report:', error);

            // Re-throw the error so the form component knows submission failed
            throw error;
        } finally {
            setIsSubmitting(false);
        }
    };

    return (
        <div className="min-h-screen bg-background">
            {/* Header */}
            <div className="border-b bg-card/50 backdrop-blur-sm">
                <div className="container mx-auto px-4 py-4">
                    <div className="flex items-center justify-between">
                        <div className="flex items-center gap-4">
                            <Link to="/" className="text-2xl font-bold text-primary">
                                AI Incident Self-Reporting
                            </Link>
                        </div>
                        <div className="flex items-center gap-2">
                            <Button variant="outline" asChild>
                                <Link to="/">
                                    <ArrowLeft className="h-4 w-4 mr-2" />
                                    Back to Dashboard
                                </Link>
                            </Button>
                        </div>
                    </div>
                </div>
            </div>

            {/* Form Content */}
            <div className="container mx-auto py-8">
                <SelfReportForm onSubmit={handleFormSubmit} isSubmitting={isSubmitting} />
            </div>
        </div>
    );
};

export default SelfReport;
