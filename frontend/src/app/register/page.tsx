'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import RegisterForm from '@/components/auth/RegisterForm';
import ThemeToggle from '@/components/ui/ThemeToggle';
import { getToken } from '@/lib/api';

export default function RegisterPage() {
  const router = useRouter();
  const [isChecking, setIsChecking] = useState(true);

  useEffect(() => {
    // Redirect to dashboard if already authenticated
    const token = getToken();
    if (token) {
      router.replace('/dashboard');
    } else {
      setIsChecking(false);
    }
  }, [router]);

  // Show loading while checking auth
  if (isChecking) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface-100 dark:bg-surface-900">
        <div className="flex flex-col items-center gap-4">
          <div className="w-12 h-12 rounded-full gradient-bg animate-pulse"></div>
          <div className="h-2 w-24 rounded skeleton"></div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen relative overflow-hidden bg-surface-100 dark:bg-surface-900">
      {/* Theme toggle in top right */}
      <div className="absolute top-4 right-4 z-10">
        <ThemeToggle />
      </div>

      {/* Decorative gradient orbs */}
      <div className="gradient-orb w-96 h-96 bg-accent-pink -top-48 -right-48" />
      <div className="gradient-orb w-80 h-80 bg-primary-500 -bottom-40 -left-40" />
      <div className="gradient-orb w-64 h-64 bg-accent-orange top-1/3 right-1/4 opacity-30" />

      {/* Content */}
      <div className="relative z-10 flex items-center justify-center min-h-screen py-12 px-4 sm:px-6 lg:px-8">
        <div className="w-full max-w-md animate-fade-in">
          {/* Logo/Brand */}
          <div className="text-center mb-8">
            <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl gradient-bg shadow-glow-md mb-4">
              <svg className="w-8 h-8 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
              </svg>
            </div>
            <h1 className="text-3xl font-bold gradient-text">Todo App</h1>
            <p className="mt-2 text-surface-600 dark:text-surface-400">
              Create your account to get started
            </p>
          </div>

          {/* Register Form Card */}
          <RegisterForm />
        </div>
      </div>
    </div>
  );
}
