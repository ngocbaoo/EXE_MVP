type RecognitionEvent = {
    results: ArrayLike<{
        isFinal: boolean;
        0: {
            transcript: string;
        };
    }>;
};

type RecognitionErrorEvent = {
    error?: string;
};

type BrowserRecognition = {
    lang: string;
    interimResults: boolean;
    continuous: boolean;
    maxAlternatives: number;
    onresult: ((event: RecognitionEvent) => void) | null;
    onerror: ((event: RecognitionErrorEvent) => void) | null;
    start: () => void;
    stop: () => void;
};

type SpeechRecognitionConstructor = new () => BrowserRecognition;

export interface SpeechRecognitionController {
    supported: boolean;
    start: () => void;
    stop: () => void;
    dispose: () => void;
}

export interface SpeechRecognitionOptions {
    language?: string;
    onInterim: (text: string) => void;
    onError?: (message: string) => void;
}

declare global {
    interface Window {
        webkitSpeechRecognition?: SpeechRecognitionConstructor;
        SpeechRecognition?: SpeechRecognitionConstructor;
    }
}

export const createSpeechRecognitionController = (
    options: SpeechRecognitionOptions
): SpeechRecognitionController => {
    const RecognitionClass = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!RecognitionClass) {
        return {
            supported: false,
            start: () => undefined,
            stop: () => undefined,
            dispose: () => undefined,
        };
    }

    const recognition = new RecognitionClass();
    recognition.lang = options.language || 'vi-VN';
    recognition.interimResults = true;
    recognition.continuous = true;
    recognition.maxAlternatives = 1;

    recognition.onresult = (event: RecognitionEvent) => {
        let transcriptText = '';
        for (let index = 0; index < event.results.length; index += 1) {
            const result = event.results[index];
            if (!result) {
                continue;
            }
            const transcript = result[0]?.transcript || '';
            if (transcript) {
                transcriptText += `${transcript} `;
            }
        }
        options.onInterim(transcriptText.trim());
    };

    recognition.onerror = (event: RecognitionErrorEvent) => {
        if (options.onError) {
            options.onError(event.error || 'speech_recognition_error');
        }
    };

    return {
        supported: true,
        start: () => {
            try {
                recognition.start();
            } catch {
                // Ignore browser exceptions when start is called repeatedly.
            }
        },
        stop: () => {
            try {
                recognition.stop();
            } catch {
                // Ignore stop exceptions for browsers that already stopped capture.
            }
        },
        dispose: () => {
            try {
                recognition.stop();
            } catch {
                // No-op
            }
        },
    };
};
